import type { BoxProps, InputElementProps } from "@chakra-ui/react"
import { Group, InputElement } from "@chakra-ui/react"
import * as React from "react"
// https://v2.chakra-ui.com/docs/styled-system/style-props

export interface InputGroupProps extends BoxProps {
  startElementProps?: InputElementProps
  endElementProps?: InputElementProps
  startElement?: React.ReactNode
  endElement?: React.ReactNode
  children: React.ReactElement<InputElementProps>
  startOffset?: InputElementProps["paddingStart"]
  endOffset?: InputElementProps["paddingEnd"]
}

export const InputGroup = React.forwardRef<HTMLDivElement, InputGroupProps>(
  function InputGroup(props, ref) {
    const {
      startElement,
      startElementProps,
      endElement,
      endElementProps,
      children,
      startOffset = "6px",
      endOffset = "6px",
      ...rest
    } = props
    // React.Children.only(...) Ensures that children is exactly one valid React element.
    // If children is:
    // more than one element (an array) → ❌ throws an error
    // null, undefined, or invalid → ❌ throws an error
    // exactly one valid React element → ✅ returns it
    // This is a safety check.
    
    // <React.ReactElement<InputElementProps>>
    // This is a TypeScript type assertion — it tells the compiler:
    // "Assume that this child is a React element that accepts InputElementProps."
    const child = React.Children.only<React.ReactElement<InputElementProps>>(children)

    return (
      <Group ref={ref} {...rest}>
        {/* pointerEvents="none" ensures this is non-interactive (e.g., if it's an icon). */}
        {startElement && (
          <InputElement pointerEvents="none" {...startElementProps}>
            {startElement}
          </InputElement>
        )}
        {/* only clone element and props keys, the props values are not defined, the props values are defined in second parameters */}
        {React.cloneElement(child, {
          ...(startElement && {
            ps: `calc(var(--input-height) - ${startOffset})`,
          }),
          ...(endElement && { pe: `calc(var(--input-height) - ${endOffset})` }),
          ...children.props,
        })}
        {endElement && (
          <InputElement placement="end" {...endElementProps}>
            {endElement}
          </InputElement>
        )}
      </Group>
    )
  },
)