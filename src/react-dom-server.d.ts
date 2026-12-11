/** The one function of react-dom/server that the render tests call: react-dom ships no types of its own (R-079). */
declare module "react-dom/server" {
  import type { ReactElement } from "react";

  export function renderToStaticMarkup(element: Readonly<ReactElement>): string;
}
