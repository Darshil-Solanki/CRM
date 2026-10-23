import { useState, type FormEvent } from "react";

import {
  useCreateActivity,
  useDeleteActivity,
  useEmailTemplates,
  useSendEmail,
  useSetTaskCompleted,
  useTimeline,
} from "../api/queries";
import { ACTIVITY_KINDS, ACTIVITY_LABELS, type Activity, type ActivityKind } from "../api/types";
import { Card, ErrorMessage, buttonClass, inputClass } from "./ui";

export function Timeline({ customerId, hasEmail }: { customerId: number; hasEmail: boolean }) {
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <TimelineList customerId={customerId} />
      </div>
      <div className="space-y-6">
        <LogActivityCard customerId={customerId} />
        <SendEmailCard customerId={customerId} hasEmail={hasEmail} />
      </div>
    </div>
  );
}

function TimelineList({ customerId }: { customerId: number }) {
  const timeline = useTimeline(customerId);
  const setCompleted = useSetTaskCompleted(customerId);
  const deleteActivity = useDeleteActivity(customerId);

  return (
    <Card title="Timeline">
      <ErrorMessage error={setCompleted.error ?? deleteActivity.error} />
      {timeline.isPending ? (
        <p className="text-sm text-slate-500">Loading…</p>
      ) : timeline.error ? (
        <ErrorMessage error={timeline.error} />
      ) : timeline.data.results.length === 0 ? (
        <p className="text-sm text-slate-500">Nothing logged yet.</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {timeline.data.results.map((activity) => (
            <TimelineItem
              key={activity.id}
              activity={activity}
              onToggle={(completed) => setCompleted.mutate({ id: activity.id, completed })}
              onDelete={() => {
                if (window.confirm(`Delete "${activity.subject}"?`)) {
                  deleteActivity.mutate(activity.id);
                }
              }}
            />
          ))}
        </ul>
      )}
    </Card>
  );
}

function TimelineItem({
  activity,
  onToggle,
  onDelete,
}: {
  activity: Activity;
  onToggle: (completed: boolean) => void;
  onDelete: () => void;
}) {
  const isTask = activity.kind === "task";
  return (
    <li className="flex gap-3 py-3 text-sm">
      {isTask && (
        <input
          type="checkbox"
          aria-label={`Mark "${activity.subject}" as done`}
          className="mt-1"
          checked={activity.completed}
          onChange={(e) => onToggle(e.target.checked)}
        />
      )}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {ACTIVITY_LABELS[activity.kind]}
          </span>
          <span
            // Only a done task is struck through; sent emails are also stored as completed.
            className={`font-medium ${isTask && activity.completed ? "text-slate-400 line-through" : "text-slate-800"}`}
          >
            {activity.subject}
          </span>
        </div>
        {activity.body && (
          <p className="mt-1 whitespace-pre-line text-slate-600">{activity.body}</p>
        )}
        <p className="mt-1 text-xs text-slate-400">
          {new Date(activity.date_created).toLocaleString()}
          {activity.created_by_name && ` · ${activity.created_by_name}`}
          {activity.due_at && ` · due ${new Date(activity.due_at).toLocaleDateString()}`}
        </p>
      </div>
      <button
        className="self-start text-xs text-slate-400 hover:text-red-700"
        aria-label={`Delete "${activity.subject}"`}
        onClick={onDelete}
      >
        Delete
      </button>
    </li>
  );
}

function LogActivityCard({ customerId }: { customerId: number }) {
  const createActivity = useCreateActivity(customerId);
  const [kind, setKind] = useState<ActivityKind>("note");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [dueDate, setDueDate] = useState("");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    createActivity.mutate(
      {
        kind,
        subject,
        body,
        // Only tasks take a due date. The date input is a day, so send the end of that day.
        due_at: kind === "task" && dueDate ? new Date(`${dueDate}T23:59:00`).toISOString() : null,
      },
      {
        onSuccess: () => {
          setSubject("");
          setBody("");
          setDueDate("");
        },
      },
    );
  }

  return (
    <Card title="Log activity">
      <form onSubmit={handleSubmit} className="space-y-3">
        <select
          className={inputClass}
          value={kind}
          onChange={(e) => setKind(e.target.value as ActivityKind)}
        >
          {ACTIVITY_KINDS.filter((k) => k !== "email").map((k) => (
            <option key={k} value={k}>
              {ACTIVITY_LABELS[k]}
            </option>
          ))}
        </select>
        <input
          className={inputClass}
          placeholder="Subject"
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          required
        />
        <textarea
          className={inputClass}
          placeholder="Details (optional)"
          rows={3}
          value={body}
          onChange={(e) => setBody(e.target.value)}
        />
        {kind === "task" && (
          <label className="block text-sm text-slate-600">
            Due date
            <input
              type="date"
              className={`${inputClass} mt-1`}
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
            />
          </label>
        )}
        <ErrorMessage error={createActivity.error} />
        <button className={buttonClass} disabled={createActivity.isPending} type="submit">
          Save
        </button>
      </form>
    </Card>
  );
}

function SendEmailCard({ customerId, hasEmail }: { customerId: number; hasEmail: boolean }) {
  const sendEmail = useSendEmail(customerId);
  const templates = useEmailTemplates();
  const [templateId, setTemplateId] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [queued, setQueued] = useState(false);

  // Picking a template fills in its text, which can still be edited. Placeholders
  // such as {{ customer.name }} are filled in by the server when sending.
  function chooseTemplate(id: string) {
    setTemplateId(id);
    const template = templates.data?.find((t) => String(t.id) === id);
    if (template) {
      setSubject(template.subject);
      setBody(template.body);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setQueued(false);
    sendEmail.mutate(
      { template: templateId ? Number(templateId) : null, subject, body },
      {
        onSuccess: () => {
          setQueued(true);
          setTemplateId("");
          setSubject("");
          setBody("");
        },
      },
    );
  }

  return (
    <Card title="Send email">
      {!hasEmail ? (
        <p className="text-sm text-slate-500">
          Add an email address to this customer to send email.
        </p>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-3">
          {templates.data && templates.data.length > 0 && (
            <select
              aria-label="Email template"
              className={inputClass}
              value={templateId}
              onChange={(e) => chooseTemplate(e.target.value)}
            >
              <option value="">No template</option>
              {templates.data.map((template) => (
                <option key={template.id} value={template.id}>
                  {template.name}
                </option>
              ))}
            </select>
          )}
          <input
            className={inputClass}
            placeholder="Subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            required
          />
          <textarea
            className={inputClass}
            placeholder="Message"
            rows={4}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            required
          />
          <ErrorMessage error={sendEmail.error} />
          {queued && (
            <p className="text-sm text-emerald-700">
              Email queued. It will appear on the timeline once sent.
            </p>
          )}
          <button className={buttonClass} disabled={sendEmail.isPending} type="submit">
            Send
          </button>
        </form>
      )}
    </Card>
  );
}
