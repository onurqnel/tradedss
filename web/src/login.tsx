import {
  useEffect,
  useEffectEvent,
  useId,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { flushSync } from "react-dom";

import { cn } from "@/lib/utils";

import { hasSession, signIn, signUp as createAccount } from "./api/client";
import { decoration, Flickering, tagline, Words } from "./landing";
import { Guides, inset, rule, Rule } from "./pricing";

// The sign-in page: one form at a time in the pricing page's ruled grid (`pricing.tsx`), from lg
// its heading left of the divider and its fields right of it, the heading's corners marked by
// the small squares, and below lg the heading over the fields between the guide lines. Sign up takes Sign in's place at `#/login?signup`. A production build sends a
// valid submit's email and password, and nothing else typed, to the API and says how it went, an
// accepted sign-up on the Sign in form that takes its place; a development build has no sign-in,
// so a valid submit says so and sends nothing.

type FieldSpec = {
  name: string;
  label: string;
  type: "text" | "email" | "password";
  autoComplete: string;
  missing: string;
};

type FormSpec = {
  title: string;
  note: string;
  // the link to the other form: its question, its action and its address
  other: [string, string, string];
  fields: FieldSpec[];
  // what a valid submit says in a development build
  notice: string;
  // in a production build: the request a valid submit makes, what each code Supabase may refuse
  // it with says, and any other failure
  send: (email: string, password: string) => Promise<string | null>;
  messages: Record<string, string>;
  failed: string;
};

const tooMany = "Too many tries. Wait a few minutes, then try again.";
const signedUp = "Sign-up successful.";

const email: FieldSpec = {
  name: "email",
  label: "Email",
  type: "email",
  autoComplete: "email",
  missing: "Enter your email address.",
};

const signInForm: FormSpec = {
  title: "Sign in",
  note: "Back for the close",
  other: ["No account yet?", "Sign up", "#/login?signup"],
  fields: [
    email,
    {
      name: "password",
      label: "Password",
      type: "password",
      autoComplete: "current-password",
      missing: "Enter your password.",
    },
  ],
  notice: "Sign-in is not open yet. Nothing was sent.",
  send: signIn,
  messages: {
    invalid_credentials: "Wrong email or password.",
    over_request_rate_limit: tooMany,
  },
  failed: "Sign-in failed. Try again.",
};

const signUpForm: FormSpec = {
  title: "Sign up",
  note: "Start at the next close",
  other: ["Have an account?", "Sign in", "#/login"],
  fields: [
    {
      name: "name",
      label: "Name",
      type: "text",
      autoComplete: "name",
      missing: "Enter your name.",
    },
    email,
    {
      name: "password",
      label: "New password",
      type: "password",
      autoComplete: "new-password",
      missing: "Choose a password.",
    },
    {
      name: "repeat",
      label: "Repeat password",
      type: "password",
      autoComplete: "new-password",
      missing: "Enter the password again.",
    },
  ],
  notice: "Sign-up is not open yet. Nothing was sent.",
  send: createAccount,
  messages: {
    signup_disabled: "Sign-up is closed.",
    user_already_exists: "An account with this email exists. Sign in instead.",
    weak_password: "This password is too weak. Choose a stronger one.",
    over_request_rate_limit: tooMany,
  },
  failed: "Sign-up failed. Try again.",
};

// the heading's four corners, on the crossings of the lines: the left guide line and the divider
const squares = [
  "top-0 left-0 -translate-1/2",
  "top-0 left-1/2 -translate-1/2",
  "bottom-0 left-0 -translate-x-1/2 translate-y-1/2",
  "bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2",
];

// a radio or a checkbox, drawn as the pricing page's bullets: filled when chosen
const box = cn(
  "size-2.5 shrink-0 animate-word-appear appearance-none border border-current outline-none checked:bg-current motion-reduce:animate-none",
  decoration,
);

// A row's hover band and focus ring; a text field shows the ring on any focus, a box on a
// keyboard's only.
const band = "relative transition hover:bg-foreground/5";
const ring =
  "focus-within:outline-2 focus-within:-outline-offset-2 focus-within:outline-ring";
const keyRing =
  "has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-ring";

// What is wrong with a field, in the page's own words: the browser's check finds it
// (`validity`), but its message follows the browser's language and quotes what was typed. A
// field fails only by being empty, by not being an email address or, the repeated password, by
// differing from the new one.
function wrong(input: HTMLInputElement | HTMLTextAreaElement) {
  const { valueMissing, typeMismatch } = input.validity;
  if (valueMissing) return input.dataset.missing ?? "";
  if (typeMismatch) return "Enter an email address like name@example.com.";
  return "The passwords do not match.";
}

// Every field of the form the browser's check finds wanting, by its name.
function check(form: HTMLFormElement) {
  const password = form.elements.namedItem("password");
  const repeat = form.elements.namedItem("repeat");
  if (
    password instanceof HTMLInputElement &&
    repeat instanceof HTMLInputElement
  )
    repeat.setCustomValidity(repeat.value === password.value ? "" : "differs");
  const found: Record<string, string> = {};
  for (const element of form.elements)
    if (
      (element instanceof HTMLInputElement ||
        element instanceof HTMLTextAreaElement) &&
      !element.validity.valid
    )
      found[element.name] = wrong(element);
  return found;
}

// A form checked by `check` on submit: what is wrong, by field name, and whether the last
// submit found nothing wrong, which `onValid` then gets; `form` goes on the form element. A
// shown error follows the typing; a new one waits for the next submit. A form that opens with a
// notice counts as sent until its first submit (`sentAtFirst`).
export function useCheckedForm(
  onValid?: (form: HTMLFormElement) => void,
  sentAtFirst = false,
) {
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [sent, setSent] = useState(sentAtFirst);
  const form = {
    noValidate: true,
    onInput: (event: FormEvent<HTMLFormElement>) => {
      const found = check(event.currentTarget);
      setErrors((shown) =>
        Object.fromEntries(
          Object.entries(found).filter(([name]) => name in shown),
        ),
      );
    },
    onSubmit: (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const found = check(event.currentTarget);
      // the errors are in the page before the first wanting field takes the focus
      flushSync(() => {
        setErrors(found);
        setSent(Object.keys(found).length === 0);
      });
      event.currentTarget
        .querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
      if (Object.keys(found).length === 0) onValid?.(event.currentTarget);
    },
  };
  return { errors, sent, form };
}

function Problem({
  id,
  className,
  children,
}: {
  id: string;
  className: string;
  children: ReactNode;
}) {
  return (
    <p
      id={id}
      className={cn(
        inset,
        "flex items-center gap-3 text-xs sm:text-sm",
        className,
      )}
    >
      <span
        aria-hidden="true"
        className={cn("size-1.5 shrink-0 bg-current", decoration)}
      />
      {children}
    </p>
  );
}

// A field's row: its label, what is wrong once a submit has found it wanting, and its input,
// holding `value` at first. The label and the input carry the column's padding, so a click in
// the row's margin reaches the input too. The first row's line is the grid's own. Given
// `status`, the id of the form's status region, the input takes the focus and the region
// describes it: a region inserted already holding its notice may go unannounced, a focused
// field's description is read.
function Field({
  field,
  row,
  offset,
  error,
  value,
  status,
}: {
  field: FieldSpec;
  row: number;
  offset: number;
  error: string | undefined;
  value: string | undefined;
  status: string | undefined;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (status !== undefined) input.current?.focus();
  }, [status]);
  return (
    <div className={cn(band, ring)}>
      {row > 0 && <Rule place={rule.top} delay={750 + row * 100 - offset} />}
      <label htmlFor={id} className={cn(inset, tagline, "block pt-6")}>
        <Words
          start={1300 + row * 100 - offset}
          step={50}
          words={field.label.split(" ")}
        />
      </label>
      {error !== undefined && (
        <Problem id={`${id}-error`} className="pt-3">
          {error}
        </Problem>
      )}
      <input
        ref={input}
        id={id}
        name={field.name}
        type={field.type}
        required
        autoComplete={field.autoComplete}
        data-missing={field.missing}
        placeholder={field.type === "email" ? "name@example.com" : undefined}
        defaultValue={value}
        aria-invalid={error !== undefined}
        aria-describedby={error === undefined ? status : `${id}-error`}
        className={cn(
          inset,
          "block w-full animate-word-appear pt-3 pb-6 text-base font-light outline-none motion-reduce:animate-none sm:text-lg",
        )}
        style={{ animationDelay: `${1350 + row * 100 - offset}ms` }}
      />
    </div>
  );
}

// The plan, Free or Pro, one row each, Free chosen at first. Nothing is charged here.
function Plan({ row, offset }: { row: number; offset: number }) {
  return (
    <fieldset className="relative">
      <Rule place={rule.top} delay={750 + row * 100 - offset} />
      <legend className={cn(inset, tagline, "float-left w-full pt-6")}>
        <Words start={1300 + row * 100 - offset} step={0} words={["Plan"]} />
      </legend>
      {["Free", "Pro"].map((plan, index) => (
        <label
          key={plan}
          className={cn(
            inset,
            band,
            keyRing,
            "clear-left flex cursor-pointer items-center gap-4 text-base font-light sm:text-lg",
            index === 0 ? "pt-3 pb-6" : "py-6",
          )}
        >
          {index > 0 && (
            <Rule place={rule.top} delay={800 + row * 100 - offset} />
          )}
          <input
            type="radio"
            name="plan"
            value={plan.toLowerCase()}
            defaultChecked={index === 0}
            className={box}
            style={{
              animationDelay: `${1350 + row * 100 + index * 50 - offset}ms`,
            }}
          />
          <span>
            <Words
              start={1350 + row * 100 + index * 50 - offset}
              step={0}
              words={[plan]}
            />
          </span>
        </label>
      ))}
    </fieldset>
  );
}

function Consent({
  row,
  offset,
  error,
}: {
  row: number;
  offset: number;
  error: string | undefined;
}) {
  const id = useId();
  return (
    <div className={cn(band, keyRing)}>
      <Rule place={rule.top} delay={750 + row * 100 - offset} />
      {error !== undefined && (
        <Problem id={`${id}-error`} className="pt-6">
          {error}
        </Problem>
      )}
      <label
        className={cn(
          inset,
          "flex cursor-pointer items-baseline gap-4 pb-6 text-xs sm:text-sm",
          error === undefined ? "pt-6" : "pt-3",
        )}
      >
        <input
          type="checkbox"
          name="consent"
          required
          data-missing="Confirm this to sign up."
          aria-invalid={error !== undefined}
          aria-describedby={error === undefined ? undefined : `${id}-error`}
          className={box}
          style={{ animationDelay: `${1350 + row * 100 - offset}ms` }}
        />
        <span>
          <Words
            start={1350 + row * 100 - offset}
            step={30}
            words={"I understand TradeDSS is decision support, not investment advice.".split(
              " ",
            )}
          />
        </span>
      </label>
    </div>
  );
}

function AccountForm({
  form,
  detailed,
  offset,
  heading,
  joined,
  onDone,
}: {
  form: FormSpec;
  detailed: boolean;
  offset: number;
  heading: string;
  // the address a sign-up just created, on the Sign in form that takes its place
  joined: string | undefined;
  // what a valid submit the API accepts leads to, given its email (a production build)
  onDone: (email: string) => void;
}) {
  const status = useId();
  // what the API's answer to the last valid submit says (a production build); a form a sign-up
  // opened starts with its notice
  const [answer, setAnswer] = useState(joined === undefined ? null : signedUp);
  async function send(element: HTMLFormElement) {
    setAnswer(null);
    const data = new FormData(element);
    const email = String(data.get("email"));
    const code = await form.send(email, String(data.get("password")));
    if (code === null) onDone(email);
    else setAnswer(form.messages[code] ?? form.failed);
  }
  const {
    errors,
    sent,
    form: checked,
  } = useCheckedForm(
    import.meta.env.PROD ? (element) => void send(element) : undefined,
    joined !== undefined,
  );
  const notice = import.meta.env.PROD ? answer : form.notice;
  const rows = form.fields.length + (detailed ? 2 : 0);
  return (
    <form {...checked} aria-labelledby={heading} className="relative">
      {/* below lg the heading stands over the fields */}
      <Rule place={cn(rule.top, "lg:hidden")} delay={500} />
      {form.fields.map((field, row) => (
        <Field
          key={field.name}
          field={field}
          row={row}
          offset={offset}
          error={errors[field.name]}
          value={field.name === "email" ? joined : undefined}
          status={
            joined !== undefined && field.name === "password"
              ? status
              : undefined
          }
        />
      ))}
      {detailed && <Plan row={form.fields.length} offset={offset} />}
      {detailed && (
        <Consent
          row={form.fields.length + 1}
          offset={offset}
          error={errors.consent}
        />
      )}
      <button
        type="submit"
        className={cn(
          inset,
          "relative w-full cursor-pointer py-8 text-left text-base font-medium sm:text-xl tracking-tight transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring",
        )}
      >
        <Rule place={rule.top} delay={750 + rows * 100 - offset} />
        <Words
          start={1300 + rows * 100 - offset}
          step={75}
          words={[...form.title.split(" "), "→"]}
        />
      </button>
      {/* a status region, always in the page, so a screen reader announces the notice when
          it appears; a notice the form opens with describes the focused field instead */}
      <output
        id={status}
        className={cn(inset, tagline, "block", sent && notice && "pb-8")}
      >
        {sent && notice && (
          <Words key={notice} start={0} step={50} words={notice.split(" ")} />
        )}
      </output>
    </form>
  );
}

export function Login({
  signUp,
  askSession,
  onSignedIn,
}: {
  signUp: boolean;
  askSession: boolean;
  onSignedIn: () => void;
}) {
  // A production build at #/login asks once whether the browser holds a session, and sends one
  // that does on to the evening views.
  const signedIn = useEffectEvent(onSignedIn);
  useEffect(() => {
    if (!import.meta.env.PROD || !askSession) return;
    const controller = new AbortController();
    void hasSession(controller.signal).then((yes) => {
      if (yes && !controller.signal.aborted) signedIn();
    });
    return () => controller.abort();
  }, [askSession]);
  const heading = useId();
  // after a switch the form's words come in at once, not after the page's lines, and a switch to
  // Sign up drops the address an accepted sign-up left for Sign in (state adjusted while
  // rendering)
  const [shown, setShown] = useState(signUp);
  const [switched, setSwitched] = useState(false);
  const [joined, setJoined] = useState<string>();
  if (shown !== signUp) {
    setShown(signUp);
    setSwitched(true);
    if (signUp) setJoined(undefined);
  }
  const offset = switched ? 1000 : 0;
  const form = signUp ? signUpForm : signInForm;
  const [question, action, href] = form.other;
  return (
    <main
      lang="en"
      className="relative isolate flex min-h-svh flex-col justify-center gap-10 pt-32 pb-16"
    >
      <Guides />
      <div className="mx-(--gutter) px-4 text-center">
        <p className={cn(tagline, "mb-6 font-semibold")}>
          <Words
            start={0}
            step={100}
            words={[<Flickering key="Account" word="Account" />]}
          />
        </p>
        <h1 className="text-2xl leading-tight font-extralight tracking-tight text-balance md:text-4xl">
          <Words
            start={800}
            step={75}
            words={"Your setups, every close.".split(" ")}
          />
        </h1>
      </div>

      <div className="relative">
        <Rule place={rule.top} delay={250} />
        <Rule place={rule.bottom} delay={1150} />
        <div className="relative mx-(--gutter) grid lg:grid-cols-2">
          <Rule place={cn(rule.left, "left-1/2 max-lg:hidden")} delay={500} />
          {squares.map((place, corner) => (
            <span
              key={place}
              aria-hidden="true"
              className={cn(
                "absolute hidden size-2 animate-word-appear bg-current/30 motion-reduce:animate-none lg:block",
                place,
                decoration,
              )}
              style={{ animationDelay: `${1700 + corner * 100}ms` }}
            />
          ))}
          <div className={cn(inset, "py-10 sm:py-16")}>
            <div key={form.title}>
              <h2
                id={heading}
                className="text-3xl font-medium tracking-tight sm:text-[2.5rem]/12"
              >
                <Words
                  start={1200 - offset}
                  step={75}
                  words={form.title.split(" ")}
                />
              </h2>
              <p className={cn(tagline, "mt-3")}>
                <Words
                  start={1300 - offset}
                  step={50}
                  words={form.note.split(" ")}
                />
              </p>
            </div>
            {/* one link for both forms, so the focus stays on it across a switch */}
            <a
              href={href}
              className="-mx-2 mt-10 inline-block px-2 py-1 text-base font-light sm:text-lg transition hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-ring"
            >
              <Words
                key={form.title}
                start={1400 - offset}
                step={50}
                words={[...question.split(" "), ...action.split(" "), "→"]}
              />
            </a>
          </div>
          <AccountForm
            key={form.title}
            form={form}
            detailed={signUp}
            offset={offset}
            heading={heading}
            // none on the Sign up form in the render before the hash switches
            joined={signUp ? undefined : joined}
            onDone={
              signUp
                ? (email) => {
                    setJoined(email);
                    // in the Sign up form's place in the history, so Back does not reopen it
                    // emptied
                    window.location.replace("#/login");
                  }
                : onSignedIn
            }
          />
        </div>
      </div>
    </main>
  );
}
