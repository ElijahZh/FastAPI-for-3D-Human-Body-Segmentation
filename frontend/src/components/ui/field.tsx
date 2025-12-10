import { Field as ChakraField } from "@chakra-ui/react"
import * as React from "react"

// Inherits all props from ChakraField.RootProps except the label prop (hence Omit<..., "label">)
export interface FieldProps extends Omit<ChakraField.RootProps, "label"> {
  label?: React.ReactNode
  helperText?: React.ReactNode
  errorText?: React.ReactNode
  optionalText?: React.ReactNode
}

export const Field = React.forwardRef<HTMLDivElement, FieldProps>(
  function Field(props, ref) {
    const { label, children, helperText, errorText, optionalText, ...rest } = props
    return (
      <ChakraField.Root ref={ref} {...rest}>
        {/* If label is provided, it renders a label element 
            Inside it, RequiredIndicator adds a “*” or similar unless the field is optional
            If not required, it shows optionalText (like “(optional)”) */}

        {label && (
          <ChakraField.Label>
            {label}
            <ChakraField.RequiredIndicator fallback={optionalText} />
          </ChakraField.Label>
        )}
        {children}
        {helperText && (
          <ChakraField.HelperText>{helperText}</ChakraField.HelperText>
        )}
        {errorText && (
          <ChakraField.ErrorText>{errorText}</ChakraField.ErrorText>
        )}
      </ChakraField.Root>
    )
  },
)