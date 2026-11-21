import { useState, type SubmitEvent } from "react";

import { es } from "../i18n/es";

interface Props {
  pending: boolean;
  onAsk: (question: string) => void;
}

// The service rejects a blank question or one over 500 characters (api/openapi.yaml).
const MAX_QUESTION_CHARS = 500;
const NOT_BLANK = ".*\\S.*";

export function AskForm({ pending, onAsk }: Props) {
  const [question, setQuestion] = useState("");

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    onAsk(question);
  }

  return (
    <form className="ask" onSubmit={submit}>
      <label htmlFor="question">{es.ask.label}</label>
      <div className="ask-row">
        <input
          id="question"
          type="text"
          required
          maxLength={MAX_QUESTION_CHARS}
          pattern={NOT_BLANK}
          title={es.ask.hint}
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
          }}
        />
        <button type="submit" disabled={pending}>
          {pending ? es.ask.pending : es.ask.submit}
        </button>
      </div>
    </form>
  );
}
