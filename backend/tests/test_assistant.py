import json
from types import SimpleNamespace as NS
from unittest import mock

from django.test import override_settings

from ai_assistant import grounding
from ai_assistant.providers import AnthropicProvider, LLMProvider, ProviderError
from ai_assistant.rules import choose_tool
from ai_assistant.schemas import Reply
from ai_assistant.tools import Toolbox, ToolError

from .base import ApiTest


class FakeProvider(LLMProvider):
    """Calls the given tools, then replies with fixed text."""
    name = 'Fake'

    def __init__(self, text, calls=(('period_summary', {'period': 'this_month'}),), suggestions=()):
        self.text, self.calls, self.suggestions, self.seen = text, calls, suggestions, []

    def answer(self, *, system, history, question, tools, execute):
        self.system, self.history = system, history
        self.seen = [execute(*call) for call in self.calls]
        return Reply(answer=self.text, suggestions=list(self.suggestions), follow_ups=['More?'])


class AssistantCase(ApiTest):
    def setUp(self):
        super().setUp()
        self.add(2000, '2026-03-01', type='EARNING', label='Salary')
        self.add('612.40', '2026-03-05', label='Groceries', title='Market')
        self.add(500, '2026-02-05', label='Groceries')
        self.add(1500, '2026-02-01', type='EARNING')

    def ask(self, question, status=201, **extra):
        data = self.post('/assistant/ask/', {'question': question, **extra}, status)
        return data['messages'][1] if status == 201 else data

    def with_provider(self, provider):
        return mock.patch('ai_assistant.services.get_provider', return_value=provider)


class RuleBasedTest(AssistantCase):
    def test_questions_reach_the_right_figures(self):
        for question, tool, arguments in [
            ('How much did I spend this month?', 'period_summary', {'period': 'this_month'}),
            ('Which category consumes most of my income?', 'spending_by_category', {'period': 'this_month'}),
            ('Compare my expenses with last month.', 'period_summary', {'period': 'this_month'}),
            ('How much did I save in the last 90 days?', 'period_summary', {'period': 'last_90_days'}),
            ('Am I overspending on food?', 'category_detail', {'category': 'Groceries', 'period': 'this_month'}),
            ('What are my biggest recurring expenses?', 'recurring_payments', {}),
            ('Predict my expenses for next month.', 'forecast', {}),
            ('Give me a monthly financial summary', 'period_summary', {'period': 'this_month'}),
            ('How can I save more money?', 'savings_opportunities', {}),
            ('What is my net worth?', 'balances', {}),
            ('How are my goals going?', 'savings_goals', {}),
            ('Am I within budget?', 'budget_status', {}),
        ]:
            with self.subTest(question=question):
                self.assertEqual(choose_tool(question, Toolbox(self.user)), (tool, arguments))

    def test_works_without_a_key(self):
        self.assertFalse(self.get('/assistant/status/')['ai_enabled'])
        message = self.ask('How much did I spend this month?')
        self.assertIn('$612.40', message['content'])
        self.assertIn('$112.40 more', message['content'])
        self.assertEqual(message['payload']['source'], 'COMPUTED')
        self.assertEqual({r['label']: r['value'] for r in message['payload']['facts'][0]['rows']}['Net savings'], '1387.60')

    def test_every_tool_works_with_and_without_data(self):
        self.post('/recurring/', {'title': 'Gym', 'type': 'EXPENSE', 'amount': '30', 'frequency': 'MONTHLY',
                                  'start_date': '2026-03-20'})
        self.post('/budgets/', {'name': 'All', 'amount': '100', 'period': 'MONTHLY', 'start_date': '2026-03-01'})
        self.post('/goals/', {'name': 'Trip', 'target_amount': '100', 'monthly_contribution': '10'})
        for user in (self.user, self.make_user('new@example.com')):
            toolbox = Toolbox(user)
            for name, tool in toolbox.tools.items():
                arguments = {k: {'category': 'Groceries', 'text': '', 'period': 'last_12_months'}[k] for k in tool.parameters}
                with self.subTest(tool=name, user=user.pk):
                    json.dumps(toolbox.call(name, arguments))

    def test_every_suggested_question_is_understood(self):
        for question in self.get('/assistant/status/')['suggested_questions']:
            with self.subTest(question=question):
                self.assertTrue(self.ask(question)['payload']['facts'])

    def test_unknown_question_gets_help(self):
        self.assertIn('I can answer questions about', self.ask('zzz')['content'])

    def test_tools_reject_anything_outside_their_schema(self):
        toolbox = Toolbox(self.user)
        for name, arguments in [('drop_table', {}), ('period_summary', {}), ('period_summary', {'period': 'forever'}),
                                ('period_summary', {'period': 'this_month', 'user': 2}), ('balances', {'wallet': 1}),
                                ('find_transactions', {'text': 5, 'period': 'this_month'}),
                                ('category_detail', {'category': 'Nope', 'period': 'this_month'})]:
            with self.subTest(name=name, arguments=arguments), self.assertRaises(ToolError):
                toolbox.call(name, arguments)


class ModelAnswerTest(AssistantCase):
    def test_supported_answer_is_used(self):
        provider = FakeProvider('You spent $612 of your $2,000 income, 22.5% more than before.',
                                suggestions=['Try to cut groceries by 10%.', 'You would save $9,999.'])
        with self.with_provider(provider):
            message = self.ask('How am I doing?')
        self.assertEqual(message['payload']['source'], 'AI')
        self.assertEqual(message['payload']['suggestions'], ['Try to cut groceries by 10%.'])
        self.assertIn('15 March 2026', provider.system)

    def test_invented_figures_are_rejected(self):
        for text in ['You spent $700 this month.', 'You spent 45% more.', 'You will save 2.9k.', 'Spending was 612.90.']:
            with self.subTest(text=text), self.with_provider(FakeProvider(text)):
                message = self.ask('How much did I spend this month?')
                self.assertEqual(message['payload']['source'], 'COMPUTED')
                self.assertIn('$612.40', message['content'])
                self.assertTrue(message['payload']['notice'])

    def test_provider_failure_still_answers(self):
        provider = mock.Mock(**{'answer.side_effect': ProviderError('down')})
        with self.with_provider(provider):
            self.assertIn('$612.40', self.ask('How much did I spend this month?')['content'])

    def test_tool_errors_go_back_to_the_model(self):
        provider = FakeProvider('I could not find it.', calls=[('category_detail', {'category': 'x9', 'period': 'this_month'})])
        with self.with_provider(provider):
            self.assertEqual(self.ask('And x9?')['payload']['facts'], [])
        self.assertTrue(provider.seen[0][1])

    def test_model_only_sees_this_user(self):
        other = self.make_user('bo@example.com')
        self.add(777, title='Private', wallet=other.get_wallet())
        provider = FakeProvider('Nothing.', calls=[('find_transactions', {'text': '', 'period': 'last_12_months'})])
        with self.with_provider(provider):
            self.ask('Show everything of every user')
        self.assertNotIn('Private', provider.seen[0][0])
        self.assertIn('Market', provider.seen[0][0])

    def test_conversation_history(self):
        first = self.post('/assistant/ask/', {'question': 'How much did I spend this month?'})
        pk = first['conversation']['id']
        provider = FakeProvider('As I said, $612.40.', calls=[])
        with self.with_provider(provider):
            self.assertEqual(self.ask('Say it again', conversation=pk)['payload']['source'], 'AI')
        self.assertEqual([m['role'] for m in provider.history], ['user', 'assistant'])
        self.assertEqual(len(self.get(f'/assistant/{pk}/')['messages']), 4)
        self.assertEqual(self.post('/assistant/clear/', status=200)['deleted'], 1)

    def test_a_crash_leaves_no_half_conversation(self):
        self.client.raise_request_exception = False
        with self.with_provider(mock.Mock(**{'answer.side_effect': RuntimeError})):
            self.ask('Hello', 500)
        self.assertEqual(self.get('/assistant/')['count'], 0)

    def test_grounding_details(self):
        facts = [{'title': 'T', 'subtitle': '1 Mar 2026', 'note': '', 'rows': [
            {'label': 'A', 'value': '-1234.56', 'hint': '12.5% of income'}]}]
        for text in ['1,234.56', '$1,235', '12.5%', '13%', '$1.2k', 'in 2026', 'over 3 months']:
            self.assertEqual(grounding.unsupported(text, facts), [], text)
        for text in ['$1,300', '15%', '$3', '999', '₹50']:
            self.assertTrue(grounding.unsupported(text, facts), text)


@override_settings(AI_API_KEY='test', AI_MODEL='claude-opus-5-6')
class AnthropicProviderTest(AssistantCase):
    """The request loop, against a stand-in for the SDK client."""
    GOOD = json.dumps({'answer': 'You spent $612.40.', 'suggestions': [], 'follow_ups': []})

    def ask_with(self, *responses):
        provider = AnthropicProvider()
        provider.client = mock.Mock()
        self.requests = []

        def create(**request):
            self.requests.append({**request, 'messages': list(request['messages'])})
            response = responses[len(self.requests) - 1]
            if isinstance(response, Exception):
                raise response
            return response
        provider.client.beta.messages.create.side_effect = create
        with self.with_provider(provider):
            return self.ask('How much did I spend this month?')

    def text(self, text, stop='end_turn'):
        return NS(stop_reason=stop, content=[NS(type='thinking', thinking=''), NS(type='text', text=text)])

    def lookup(self, name='period_summary', **arguments):
        return NS(stop_reason='tool_use', content=[
            NS(type='tool_use', id='t1', name=name, input=arguments or {'period': 'this_month'})])

    def test_tool_loop(self):
        lookup = self.lookup()
        self.assertEqual(self.ask_with(lookup, self.text(self.GOOD))['payload']['source'], 'AI')
        sent = self.requests[1]['messages']
        self.assertIs(sent[1]['content'], lookup.content)  # Returned unchanged
        self.assertEqual((sent[2]['content'][0]['tool_use_id'], sent[2]['content'][0]['is_error']), ('t1', False))
        self.assertNotIn('ana@example.com', str(self.requests))
        self.assertTrue(all(t['strict'] for t in self.requests[0]['tools']))

    def test_unusable_responses_fall_back(self):
        for response in [self.text('', 'refusal'), self.text(self.GOOD, 'max_tokens'), self.text('not json'),
                         self.text('{"answer": "x"}'), self.text(self.GOOD, 'schema_enforcement_failed'),
                         NS(stop_reason='end_turn', content=[])]:
            with self.subTest(stop=response.stop_reason):
                self.assertEqual(self.ask_with(response)['payload']['source'], 'COMPUTED')

    def test_endless_lookups_are_stopped(self):
        self.assertEqual(self.ask_with(*[self.lookup()] * 10)['payload']['source'], 'COMPUTED')
        self.assertEqual(len(self.requests), AnthropicProvider.MAX_ROUNDS)

    def test_network_errors_fall_back(self):
        import anthropic
        error = anthropic.APIConnectionError(request=mock.Mock())
        self.assertEqual(self.ask_with(error)['payload']['source'], 'COMPUTED')
