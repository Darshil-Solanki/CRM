import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router";

import { useCreateCustomer, useCustomers } from "../api/queries";
import { useSession } from "../auth/session";
import { Card, ErrorMessage, Pagination, buttonClass, inputClass } from "../components/ui";

const PAGE_SIZE = 20;
const SEARCH_DELAY_MS = 300;

export function CustomersPage() {
  const { data: user } = useSession();
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [onlyMine, setOnlyMine] = useState(false);
  // Sales reps only ever see their own customers, so the filter is for managers.
  const canFilterByOwner = user !== undefined && user.role !== "sales";

  // Wait until typing pauses before searching, and start again from page 1.
  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const { data, error, isPending, isPlaceholderData } = useCustomers({
    page,
    search,
    owner: onlyMine && user ? user.id : null,
  });

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2">
        <Card title="Customers">
          <div className="mb-4 flex flex-wrap items-center gap-4">
            <input
              type="search"
              className={`${inputClass} max-w-xs`}
              placeholder="Search name, email or phone"
              aria-label="Search customers"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            {canFilterByOwner && (
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  checked={onlyMine}
                  onChange={(e) => {
                    setOnlyMine(e.target.checked);
                    setPage(1);
                  }}
                />
                Only my customers
              </label>
            )}
          </div>
          {isPending ? (
            <p className="text-sm text-slate-500">Loading…</p>
          ) : error ? (
            <ErrorMessage error={error} />
          ) : data.results.length === 0 ? (
            <p className="text-sm text-slate-500">
              {search || onlyMine ? "No customers match." : "No customers yet."}
            </p>
          ) : (
            <div className={isPlaceholderData ? "opacity-60" : ""}>
              <table className="w-full text-left text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="py-2 font-medium">Name</th>
                    <th className="py-2 font-medium">Email</th>
                    <th className="py-2 font-medium">Phone</th>
                    <th className="py-2 font-medium">Owner</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.results.map((customer) => (
                    <tr key={customer.id}>
                      <td className="py-2">
                        <Link
                          to={`/customers/${customer.id}`}
                          className="text-sky-700 hover:underline"
                        >
                          {customer.name || `Customer ${customer.id}`}
                        </Link>
                      </td>
                      <td className="py-2 text-slate-600">{customer.email || "—"}</td>
                      <td className="py-2 text-slate-600">{customer.phone || "—"}</td>
                      <td className="py-2 text-slate-600">{customer.owner_name ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <Pagination
                page={page}
                count={data.count}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
              />
            </div>
          )}
        </Card>
      </div>

      <NewCustomerCard />
    </div>
  );
}

function NewCustomerCard() {
  const createCustomer = useCreateCustomer();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    createCustomer.mutate(
      { name, phone, email },
      {
        onSuccess: () => {
          setName("");
          setPhone("");
          setEmail("");
        },
      },
    );
  }

  return (
    <Card title="New customer">
      <form onSubmit={handleSubmit} className="space-y-3">
        <input
          className={inputClass}
          placeholder="Name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
        <input
          className={inputClass}
          placeholder="Phone"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
        <input
          className={inputClass}
          placeholder="Email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <ErrorMessage error={createCustomer.error} />
        <button className={buttonClass} disabled={createCustomer.isPending} type="submit">
          Add customer
        </button>
      </form>
    </Card>
  );
}
