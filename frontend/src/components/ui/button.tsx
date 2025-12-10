// Type-only import for Chakra UI's <Button> props. It is only for type checking not real class
import type { ButtonProps as ChakraButtonProps } from "@chakra-ui/react"
import {
  AbsoluteCenter,
  Button as ChakraButton,
  Span,
  Spinner,
} from "@chakra-ui/react"
import * as React from "react"

interface ButtonLoadingProps {
    loading?: boolean
    loadingText?: React.ReactNode
}

// ButtonLoadingProps: Adds custom props loading (boolean) and optional loadingText.
// ButtonProps: Combines Chakra's props with the custom loading ones.
export interface ButtonProps extends ChakraButtonProps, ButtonLoadingProps {}

// Uses React.forwardRef so you can attach refs to this custom Button.
export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
function Button(props, ref) {
    // Destructuring simply matches the names of properties—not the position in which they appear.
    // disabled comes from a prop you explicitly pass: <Button disabled={true} />.
    // children comes from whatever you place inside the <Button> component. it is usually a ReactNode
    // rest collects all other props not explicitly named (like colorScheme, size, etc.).
    const { loading, disabled, loadingText, children, ...rest } = props
    return (
    <ChakraButton disabled={loading || disabled} ref={ref} {...rest}>
        {loading && !loadingText ? (
        // if loading but loadingText not defined
        <>
            <AbsoluteCenter display="inline-flex">
            <Spinner size="inherit" color="inherit" />
            </AbsoluteCenter>
            <Span opacity={0}>{children}</Span>
        </>
        ) : loading && loadingText ? (
        // if loading and loadingText defined
        <>
            <Spinner size="inherit" color="inherit" />
            {loadingText}
        </>
        ) : (
        // if not loading
        children
        )}
    </ChakraButton>
    )
},
)