import enConventions from "@locales/en/conventions.json";
import enErrors from "@locales/en/errors.json";
import enPlots from "@locales/en/plots.json";
import enRulesAlgebra from "@locales/en/rules_algebra.json";
import enRulesCalculus1d from "@locales/en/rules_calculus_1d.json";
import enRulesMultivar from "@locales/en/rules_multivar.json";
import enRulesPhysics from "@locales/en/rules_physics.json";
import enRulesSpecial from "@locales/en/rules_special.json";
import enRulesTransforms from "@locales/en/rules_transforms.json";
import enUi from "@locales/en/ui.json";
import plConventions from "@locales/pl/conventions.json";
import plErrors from "@locales/pl/errors.json";
import plPlots from "@locales/pl/plots.json";
import plRulesAlgebra from "@locales/pl/rules_algebra.json";
import plRulesCalculus1d from "@locales/pl/rules_calculus_1d.json";
import plRulesMultivar from "@locales/pl/rules_multivar.json";
import plRulesPhysics from "@locales/pl/rules_physics.json";
import plRulesSpecial from "@locales/pl/rules_special.json";
import plRulesTransforms from "@locales/pl/rules_transforms.json";
import plUi from "@locales/pl/ui.json";
import type { ClientLocale } from "@shared/generated";

export const SUPPORTED_LOCALES: readonly ClientLocale[] = ["pl", "en"] as const;

export type MessageDictionary = Record<string, string>;

const PL_MESSAGES: MessageDictionary = {
  ...plUi,
  ...plErrors,
  ...plConventions,
  ...plRulesAlgebra,
  ...plRulesCalculus1d,
  ...plRulesMultivar,
  ...plRulesSpecial,
  ...plRulesTransforms,
  ...plRulesPhysics,
  ...plPlots,
};

const EN_MESSAGES: MessageDictionary = {
  ...enUi,
  ...enErrors,
  ...enConventions,
  ...enRulesAlgebra,
  ...enRulesCalculus1d,
  ...enRulesMultivar,
  ...enRulesSpecial,
  ...enRulesTransforms,
  ...enRulesPhysics,
  ...enPlots,
};

export function isSupportedLocale(value: string): value is ClientLocale {
  return value === "pl" || value === "en";
}

export function getMessages(locale: ClientLocale): MessageDictionary {
  return locale === "en" ? EN_MESSAGES : PL_MESSAGES;
}

export function getMessageTemplate(locale: ClientLocale, key: string): string {
  const dict = getMessages(locale);
  return dict[key] ?? EN_MESSAGES[key] ?? key;
}

export function translate(
  locale: ClientLocale,
  key: string,
  params?: Record<string, unknown>,
): string {
  const template = getMessageTemplate(locale, key);
  if (!params) {
    return template;
  }
  return template.replace(/\{([a-zA-Z_][a-zA-Z0-9_]*)\}/g, (match, name: string) => {
    if (Object.prototype.hasOwnProperty.call(params, name) && params[name] !== undefined) {
      return String(params[name]);
    }
    return match;
  });
}
