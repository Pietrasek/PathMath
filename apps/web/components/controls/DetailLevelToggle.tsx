"use client";

import { SegmentedPill } from "@/components/controls/SegmentedPill";
import { translate } from "@/lib/i18n";
import type { ClientLocale, DetailLevel } from "@shared/generated";

interface DetailLevelToggleProps {
  locale: ClientLocale;
  value: DetailLevel;
  onChange: (next: DetailLevel) => void;
}

export function DetailLevelToggle({ locale, value, onChange }: DetailLevelToggleProps) {
  return (
    <SegmentedPill<DetailLevel>
      size="sm"
      ariaLabel={translate(locale, "ui.steps.detail_label")}
      value={value}
      onChange={onChange}
      options={[
        { value: "standard", label: translate(locale, "ui.steps.detail_standard") },
        { value: "detailed", label: translate(locale, "ui.steps.detail_detailed") },
      ]}
    />
  );
}
