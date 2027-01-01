import VisibilityIcon from "@mui/icons-material/Visibility";
import VisibilityOffIcon from "@mui/icons-material/VisibilityOff";
import {
  Autocomplete, Box, Checkbox, FormControlLabel, FormHelperText, IconButton, InputAdornment, MenuItem, TextField, TextFieldProps,
} from "@mui/material";
import { ReactNode, useState } from "react";
import { Control, Controller, FieldPath, FieldValues } from "react-hook-form";

interface Base<T extends FieldValues> {
  // Validation may turn the values into something else, which does not concern an input
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  control: Control<T, any, any>;
  name: FieldPath<T>;
  label: string;
  helperText?: ReactNode;
}

interface Option {
  value: string | number;
  label: ReactNode;
  disabled?: boolean;
}

/** A password field with an eye button to show what was typed. */
export function PasswordField({ label, InputProps, ...props }: Omit<TextFieldProps, "type" | "label"> & { label: string }) {
  const [visible, setVisible] = useState(false);
  return (
    <TextField {...props} label={label} type={visible ? "text" : "password"}
      // A visible password must not be "corrected" by the browser
      inputProps={{ autoCapitalize: "none", autoCorrect: "off", spellCheck: false, ...props.inputProps }}
      InputProps={{ ...InputProps, endAdornment: (
        <InputAdornment position="end">
          <IconButton size="small" edge="end" aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
            onMouseDown={(event) => event.preventDefault()} onClick={() => setVisible(!visible)}>
            {visible ? <VisibilityOffIcon fontSize="small" /> : <VisibilityIcon fontSize="small" />}
          </IconButton>
        </InputAdornment>
      ) }} />
  );
}

export function TextInput<T extends FieldValues>({ control, name, label, helperText, options, ...props }:
  Base<T> & { options?: Option[] } & Omit<TextFieldProps, "name" | "label">) {
  return (
    <Controller control={control} name={name} render={({ field: { ref, ...field }, fieldState }) => {
      const common = {
        ...props, ...field, value: field.value ?? "", inputRef: ref, label,
        error: Boolean(fieldState.error), helperText: fieldState.error?.message ?? helperText,
      };
      if (props.type === "password") return <PasswordField {...common} />;
      return (
        <TextField {...common} select={Boolean(options)}
          InputLabelProps={props.type === "date" ? { shrink: true } : props.InputLabelProps}>
          {options?.map((o) => <MenuItem key={o.value} value={o.value} disabled={o.disabled}>{o.label}</MenuItem>)}
        </TextField>
      );
    }} />
  );
}

/** Text rather than type="number", which drops what was typed when it finds it invalid. */
export function MoneyInput<T extends FieldValues>({ currency, ...props }:
  Base<T> & { currency: string } & Omit<TextFieldProps, "name" | "label">) {
  return (
    <TextInput {...props} inputProps={{ inputMode: "decimal", autoComplete: "off" }}
      InputProps={{ startAdornment: <InputAdornment position="start">{currency}</InputAdornment> }} />
  );
}

export function CheckboxInput<T extends FieldValues>({ control, name, label, helperText }: Base<T>) {
  return (
    <Controller control={control} name={name} render={({ field: { ref, value, ...field }, fieldState }) => (
      <Box>
        <FormControlLabel label={label}
          control={<Checkbox {...field} checked={Boolean(value)} inputRef={ref} size="small" />} />
        {(fieldState.error || helperText) && (
          <FormHelperText error={Boolean(fieldState.error)} sx={{ mt: -0.5, ml: 4 }}>
            {fieldState.error?.message ?? helperText}
          </FormHelperText>
        )}
      </Box>
    )} />
  );
}

export function SearchableInput<T extends FieldValues>({ control, name, label, helperText, values }: Base<T> & { values: string[] }) {
  return (
    <Controller control={control} name={name} render={({ field: { onChange, value, ref, ...field }, fieldState }) => (
      <Autocomplete {...field} options={values} value={value} disableClearable
        onChange={(_, next) => onChange(next)}
        renderInput={(params) => (
          <TextField {...params} inputRef={ref} label={label} error={Boolean(fieldState.error)}
            helperText={fieldState.error?.message ?? helperText} />
        )} />
    )} />
  );
}
