import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

// Provider and model names that only api/src/providers/ may write (T-021).
const PROVIDER_NAMES =
  "/workers[ _-]?ai|gemini|local_st|sentence.?transformers|hugging.?face|@cf\\/|qwen|bge-|shake256/i";

export default defineConfig(
  { ignores: ["**/dist/", "**/.wrangler/"] },
  js.configs.recommended,
  tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    // Size limits from docs/testing-strategy.md, section 5.
    rules: {
      complexity: ["error", 10],
      "max-depth": ["error", 3],
      "max-lines": ["error", 400],
      "max-lines-per-function": ["error", 50],
    },
  },
  {
    files: ["web/src/**/*.tsx"],
    // Visible strings live in the catalogue web/src/i18n/es.ts (CONTRIBUTING.md, Convenciones).
    rules: {
      "no-restricted-syntax": [
        "error",
        ...[
          "JSXText[value=/\\S/]",
          ":matches(JSXElement, JSXFragment) > JSXExpressionContainer > :matches(Literal[value=/\\S/], TemplateLiteral)",
          ":matches(JSXElement, JSXFragment) > JSXExpressionContainer :matches(ConditionalExpression, LogicalExpression) > :matches(Literal[value=/\\S/], TemplateLiteral)",
          "JSXAttribute[name.name=/^(alt|aria-label|placeholder|title)$/] > Literal",
          "JSXAttribute[name.name=/^(alt|aria-label|placeholder|title)$/] > JSXExpressionContainer > :matches(Literal, TemplateLiteral)",
        ].map((selector) => ({ selector, message: "Take visible text from web/src/i18n/es.ts." })),
      ],
    },
  },
  {
    files: ["api/src/**/*.ts"],
    ignores: ["api/src/providers/**"],
    // Provider names and model identifiers live only under api/src/providers/ (T-021).
    rules: {
      "no-restricted-syntax": [
        "error",
        ...["Literal[value=", "TemplateElement[value.raw=", "Identifier[name="].map(
          (attribute) => `${attribute}${PROVIDER_NAMES}]`,
        ).map((selector) => ({
          selector,
          message: "Name providers and models only under api/src/providers/.",
        })),
      ],
    },
  },
);
