import { useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";

import { downloadFile } from "../api/client";
import {
  useAttachments,
  useCustomerHistory,
  useDeleteAttachment,
  useDeleteCustomer,
  useUpdateCustomer,
  useUploadAttachment,
} from "../api/queries";
import type { Customer } from "../api/types";
import {
  Card,
  ErrorMessage,
  buttonClass,
  dangerButtonClass,
  formatBytes,
  inputClass,
  secondaryButtonClass,
} from "./ui";

// Mirrors ATTACHMENT_EXTENSIONS in crm/settings.py; the server checks again.
const ALLOWED_EXTENSIONS = ".pdf,.png,.jpg,.jpeg,.csv,.txt,.docx,.xlsx";

// Name and contact details, with edit and delete.
export function CustomerHeader({ customer }: { customer: Customer }) {
  const [editing, setEditing] = useState(false);
  const deleteCustomer = useDeleteCustomer();
  const navigate = useNavigate();

  if (editing) {
    return (
      <Card title="Edit customer">
        <EditCustomerForm customer={customer} onDone={() => setEditing(false)} />
      </Card>
    );
  }

  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-800">
          {customer.name || `Customer ${customer.id}`}
        </h1>
        <p className="text-sm text-slate-500">
          {[customer.email, customer.phone].filter(Boolean).join(" · ") || "No contact details"}
        </p>
        <p className="text-xs text-slate-400">Owner: {customer.owner_name ?? "unassigned"}</p>
      </div>
      <div className="space-y-2">
        <div className="flex gap-2">
          <button className={secondaryButtonClass} onClick={() => setEditing(true)}>
            Edit
          </button>
          <button
            className={dangerButtonClass}
            disabled={deleteCustomer.isPending}
            onClick={() => {
              if (!window.confirm(`Delete ${customer.name || "this customer"}?`)) return;
              deleteCustomer.mutate(customer.id, {
                onSuccess: () => navigate("/customers", { replace: true }),
              });
            }}
          >
            Delete
          </button>
        </div>
        {/* A customer with orders cannot be deleted; the API says so (409). */}
        <ErrorMessage error={deleteCustomer.error} />
      </div>
    </div>
  );
}

function EditCustomerForm({ customer, onDone }: { customer: Customer; onDone: () => void }) {
  const updateCustomer = useUpdateCustomer(customer.id);
  const [name, setName] = useState(customer.name);
  const [phone, setPhone] = useState(customer.phone);
  const [email, setEmail] = useState(customer.email);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    updateCustomer.mutate({ name, phone, email }, { onSuccess: onDone });
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-3 sm:grid-cols-3">
      <input
        className={inputClass}
        aria-label="Name"
        placeholder="Name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />
      <input
        className={inputClass}
        aria-label="Phone"
        placeholder="Phone"
        value={phone}
        onChange={(e) => setPhone(e.target.value)}
      />
      <input
        className={inputClass}
        aria-label="Email"
        placeholder="Email"
        type="email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />
      <div className="sm:col-span-3">
        <ErrorMessage error={updateCustomer.error} />
      </div>
      <div className="flex gap-2 sm:col-span-3">
        <button className={buttonClass} disabled={updateCustomer.isPending} type="submit">
          Save
        </button>
        <button type="button" className={secondaryButtonClass} onClick={onDone}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function AttachmentsCard({ customerId }: { customerId: number }) {
  const attachments = useAttachments(customerId);
  const upload = useUploadAttachment(customerId);
  const remove = useDeleteAttachment(customerId);
  const [downloadError, setDownloadError] = useState<unknown>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) return;
    upload.mutate(file, {
      onSuccess: () => {
        if (fileInput.current) fileInput.current.value = "";
      },
    });
  }

  function handleDownload(id: number, name: string) {
    setDownloadError(null);
    downloadFile(`/attachments/${id}/download/`, name).catch(setDownloadError);
  }

  return (
    <Card title="Attachments">
      {attachments.isPending ? (
        <p className="text-sm text-slate-500">Loading…</p>
      ) : attachments.error ? (
        <ErrorMessage error={attachments.error} />
      ) : attachments.data.length === 0 ? (
        <p className="text-sm text-slate-500">No files yet.</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {attachments.data.map((file) => (
            <li key={file.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div className="min-w-0 text-sm">
                <button
                  className="truncate text-left text-sky-700 hover:underline"
                  onClick={() => handleDownload(file.id, file.original_name)}
                >
                  {file.original_name}
                </button>
                <p className="text-xs text-slate-400">
                  {formatBytes(file.size)} · {file.uploaded_by_name ?? "unknown"} ·{" "}
                  {new Date(file.date_created).toLocaleDateString()}
                </p>
              </div>
              <button
                className={dangerButtonClass}
                disabled={remove.isPending}
                onClick={() => {
                  if (window.confirm(`Delete ${file.original_name}?`)) remove.mutate(file.id);
                }}
              >
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={handleSubmit} className="mt-4 space-y-2">
        <input
          ref={fileInput}
          type="file"
          accept={ALLOWED_EXTENSIONS}
          aria-label="File to upload"
          className="block w-full text-sm text-slate-600"
          required
        />
        <p className="text-xs text-slate-400">
          Up to 5 MB: {ALLOWED_EXTENSIONS.replaceAll(",", ", ")}
        </p>
        <ErrorMessage error={upload.error ?? remove.error ?? downloadError} />
        <button className={buttonClass} disabled={upload.isPending} type="submit">
          {upload.isPending ? "Uploading…" : "Upload"}
        </button>
      </form>
    </Card>
  );
}

export function HistoryCard({ customerId }: { customerId: number }) {
  const history = useCustomerHistory(customerId);

  return (
    <Card title="Change history">
      {history.isPending ? (
        <p className="text-sm text-slate-500">Loading…</p>
      ) : history.error ? (
        <ErrorMessage error={history.error} />
      ) : history.data.length === 0 ? (
        <p className="text-sm text-slate-500">No recorded changes.</p>
      ) : (
        <ul className="divide-y divide-slate-100 text-sm">
          {history.data.map((entry) => (
            <li key={`${entry.date}-${entry.change}`} className="py-2">
              <p className="text-slate-700">
                <span className="font-medium capitalize">{entry.change}</span> by{" "}
                {entry.user ?? "system"}
              </p>
              <p className="text-xs text-slate-500">
                {entry.name} · {entry.email || "no email"} · {entry.phone || "no phone"}
              </p>
              <p className="text-xs text-slate-400">{new Date(entry.date).toLocaleString()}</p>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
