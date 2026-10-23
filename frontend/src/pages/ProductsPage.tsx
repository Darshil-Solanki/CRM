import { useState, type FormEvent } from "react";

import { useDeleteProduct, useProducts, useSaveProduct, type ProductInput } from "../api/queries";
import { PRODUCT_CATEGORIES, type Product, type ProductCategory } from "../api/types";
import { useSession } from "../auth/session";
import {
  Card,
  ErrorMessage,
  buttonClass,
  dangerButtonClass,
  formatMoney,
  inputClass,
  secondaryButtonClass,
} from "../components/ui";

export function ProductsPage() {
  const { data: user } = useSession();
  const [category, setCategory] = useState<ProductCategory | "">("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const { data, error, isPending } = useProducts(category);
  const deleteProduct = useDeleteProduct();
  // Matches the API: only managers and admins may change products.
  const canManage = user !== undefined && user.role !== "sales";

  return (
    <div className={canManage ? "grid gap-6 lg:grid-cols-3" : ""}>
      <div className="lg:col-span-2">
        <Card title="Products">
          <select
            aria-label="Filter by category"
            className={`${inputClass} mb-4 max-w-xs`}
            value={category}
            onChange={(e) => setCategory(e.target.value as ProductCategory | "")}
          >
            <option value="">All categories</option>
            {PRODUCT_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <ErrorMessage error={deleteProduct.error} />
          {isPending ? (
            <p className="text-sm text-slate-500">Loading…</p>
          ) : error ? (
            <ErrorMessage error={error} />
          ) : data.results.length === 0 ? (
            <p className="text-sm text-slate-500">No products.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="py-2 font-medium">Name</th>
                    <th className="py-2 font-medium">Category</th>
                    <th className="py-2 font-medium">Price</th>
                    <th className="py-2 font-medium">Description</th>
                    {canManage && <th className="py-2" />}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.results.map((product) =>
                    editingId === product.id ? (
                      <tr key={product.id}>
                        <td colSpan={5} className="py-3">
                          <ProductForm product={product} onDone={() => setEditingId(null)} />
                        </td>
                      </tr>
                    ) : (
                      <tr key={product.id}>
                        <td className="py-2 font-medium text-slate-800">{product.name}</td>
                        <td className="py-2 text-slate-600">{product.category}</td>
                        <td className="py-2 text-slate-600">{formatMoney(product.price)}</td>
                        <td className="py-2 text-slate-600">{product.description || "—"}</td>
                        {canManage && (
                          <td className="py-2">
                            <div className="flex justify-end gap-2">
                              <button
                                className={secondaryButtonClass}
                                onClick={() => setEditingId(product.id)}
                              >
                                Edit
                              </button>
                              <button
                                className={dangerButtonClass}
                                disabled={deleteProduct.isPending}
                                onClick={() => {
                                  if (window.confirm(`Delete ${product.name}?`)) {
                                    deleteProduct.mutate(product.id);
                                  }
                                }}
                              >
                                Delete
                              </button>
                            </div>
                          </td>
                        )}
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {canManage && (
        <Card title="New product">
          <ProductForm />
        </Card>
      )}
    </div>
  );
}

const EMPTY: ProductInput = { name: "", price: "", category: "Indoor", description: "" };

// Creates a product, or edits `product` when given.
function ProductForm({ product, onDone }: { product?: Product; onDone?: () => void }) {
  const saveProduct = useSaveProduct();
  const [values, setValues] = useState<ProductInput>(() =>
    product
      ? {
          name: product.name,
          price: product.price,
          category: product.category,
          description: product.description,
        }
      : EMPTY,
  );

  function set<K extends keyof ProductInput>(key: K, value: ProductInput[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    saveProduct.mutate(
      { ...values, id: product?.id },
      {
        onSuccess: () => {
          if (!product) setValues(EMPTY);
          onDone?.();
        },
      },
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <input
        className={inputClass}
        placeholder="Name"
        value={values.name}
        onChange={(e) => set("name", e.target.value)}
        required
      />
      <div className="flex gap-3">
        <input
          className={inputClass}
          placeholder="Price"
          type="number"
          min="0"
          step="0.01"
          value={values.price}
          onChange={(e) => set("price", e.target.value)}
          required
        />
        <select
          className={inputClass}
          value={values.category}
          onChange={(e) => set("category", e.target.value as ProductCategory)}
        >
          {PRODUCT_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>
      <textarea
        className={inputClass}
        placeholder="Description (optional)"
        rows={2}
        value={values.description}
        onChange={(e) => set("description", e.target.value)}
      />
      <ErrorMessage error={saveProduct.error} />
      <div className="flex gap-2">
        <button className={buttonClass} disabled={saveProduct.isPending} type="submit">
          {product ? "Save" : "Add product"}
        </button>
        {onDone && (
          <button type="button" className={secondaryButtonClass} onClick={onDone}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
