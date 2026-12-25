"use client";

import { useEffect, useRef } from "react";

interface MathfieldElement extends HTMLElement {
  value: string;
  insert: (latex: string) => void;
  focus: () => void;
}

interface MathEditorProps {
  value: string;
  onChange: (latex: string) => void;
  onReadyInsert?: (insertFn: (snippet: string) => void) => void;
  placeholder?: string;
}

/** Client-side MathLive wrapper keeping cursor intact during bidirectional LaTeX sync. */
export function MathEditor({
  value,
  onChange,
  onReadyInsert,
  placeholder,
}: MathEditorProps) {
  const fieldRef = useRef<MathfieldElement | null>(null);
  const lastEmittedRef = useRef<string>(value);

  useEffect(() => {
    let active = true;
    void import("mathlive").then(() => {
      if (!active || !fieldRef.current) return;
      if (fieldRef.current.value !== value) {
        fieldRef.current.value = value;
      }
    });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const el = fieldRef.current;
    if (!el) return;
    if (value !== lastEmittedRef.current && el.value !== value) {
      el.value = value;
      lastEmittedRef.current = value;
    }
  }, [value]);

  useEffect(() => {
    const el = fieldRef.current;
    if (!el) return;

    const handleInput = () => {
      const next = el.value ?? "";
      lastEmittedRef.current = next;
      onChange(next);
    };
    el.addEventListener("input", handleInput);
    if (onReadyInsert) {
      onReadyInsert((snippet: string) => {
        if (typeof el.insert === "function") {
          el.insert(snippet);
          const next = el.value ?? "";
          lastEmittedRef.current = next;
          onChange(next);
          el.focus();
        } else {
          const next = `${lastEmittedRef.current}${snippet}`;
          lastEmittedRef.current = next;
          onChange(next);
        }
      });
    }
    return () => {
      el.removeEventListener("input", handleInput);
    };
  }, [onChange, onReadyInsert]);

  return (
    <div data-testid="mathlive-editor">
      <math-field
        ref={(node: HTMLElement | null) => {
          fieldRef.current = node as MathfieldElement | null;
        }}
        placeholder={placeholder}
      >
        {value}
      </math-field>
    </div>
  );
}
