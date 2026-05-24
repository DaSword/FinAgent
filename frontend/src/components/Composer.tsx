import { useState, useRef, useEffect } from "react";

interface Props {
  onSubmit: (text: string) => void;
  placeholder?: string;
  disabled?: boolean;
  autoFocus?: boolean;
}

export function Composer({ onSubmit, placeholder = "Ask about a ticker…", disabled, autoFocus }: Props) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (autoFocus) ref.current?.focus();
  }, [autoFocus]);

  // Auto-grow
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 180)}px`;
  }, [value]);

  const submit = () => {
    const v = value.trim();
    if (!v || disabled) return;
    onSubmit(v);
    setValue("");
  };

  return (
    <div className="border-t border-hairline bg-bone">
      <div className="max-w-[760px] mx-auto px-12 py-6">
        <div className="flex items-end gap-4">
          <textarea
            ref={ref}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
            placeholder={placeholder}
            disabled={disabled}
            rows={1}
            className="flex-1 resize-none bg-transparent border-0 border-b border-hairline focus:border-ink outline-none body text-lg leading-relaxed pb-3 placeholder:text-ink-mute placeholder:italic focus:placeholder:text-ink-mute/50 transition-colors duration-150 ease-hairline disabled:opacity-50"
          />
          <button
            onClick={submit}
            disabled={disabled || !value.trim()}
            className="label !text-[0.7rem] pb-3 hover:text-ink disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          >
            Send ↗
          </button>
        </div>
        <p className="label !text-[0.6rem] mt-2 text-ink-mute">
          Enter to send · Shift+Enter for newline
        </p>
      </div>
    </div>
  );
}
