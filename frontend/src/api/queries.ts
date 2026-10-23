import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { moveOrder } from "../pipeline/board";
import { apiFetch, fetchAllPages } from "./client";
import type {
  Activity,
  Analytics,
  Attachment,
  Customer,
  DashboardSummary,
  EmailTemplate,
  HistoryEntry,
  Me,
  Order,
  OrderStatus,
  Paginated,
  Product,
  ProductCategory,
} from "./types";

// Largest page the API allows; fewer round trips when loading whole lists.
const ALL = "page_size=100";

export interface CustomerFilters {
  page: number;
  search: string;
  owner: number | null;
}

export const queryKeys = {
  me: ["me"] as const,
  dashboard: ["dashboard"] as const,
  analytics: ["analytics"] as const,
  customers: ["customers"] as const,
  customerList: (filters: CustomerFilters) => ["customers", "list", filters] as const,
  customer: (id: number) => ["customers", "detail", id] as const,
  customerHistory: (id: number) => ["customers", "history", id] as const,
  attachments: (customerId: number) => ["attachments", customerId] as const,
  products: ["products"] as const,
  orders: ["orders"] as const,
  pipeline: ["orders", "pipeline"] as const,
  pipelineRange: (query: string) => ["orders", "pipeline", query] as const,
  customerOrders: (customerId: number) => ["orders", "customer", customerId] as const,
  timeline: (customerId: number) => ["activities", customerId] as const,
  emailTemplates: ["email-templates"] as const,
};

export function useCurrentUser(enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: () => apiFetch<Me>("/auth/me/"),
    enabled,
    retry: false,
  });
}

export function useDashboard() {
  return useQuery({
    queryKey: queryKeys.dashboard,
    queryFn: () => apiFetch<DashboardSummary>("/dashboard/"),
  });
}

export function useAnalytics() {
  return useQuery({
    queryKey: queryKeys.analytics,
    queryFn: () => apiFetch<Analytics>("/analytics/"),
  });
}

// --- Customers ---

export function useCustomers(filters: CustomerFilters) {
  const params = new URLSearchParams({ page: String(filters.page) });
  if (filters.search) params.set("search", filters.search);
  if (filters.owner !== null) params.set("owner", String(filters.owner));
  return useQuery({
    queryKey: queryKeys.customerList(filters),
    queryFn: () => apiFetch<Paginated<Customer>>(`/customers/?${params.toString()}`),
    placeholderData: keepPreviousData,
  });
}

export function useCustomer(id: number) {
  return useQuery({
    queryKey: queryKeys.customer(id),
    queryFn: () => apiFetch<Customer>(`/customers/${id}/`),
  });
}

type CustomerInput = { name: string; phone: string; email: string };

export function useCreateCustomer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CustomerInput) =>
      apiFetch<Customer>("/customers/", { method: "POST", body: JSON.stringify(input) }),
    onSuccess: () => invalidateCustomerData(queryClient),
  });
}

export function useUpdateCustomer(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CustomerInput) =>
      apiFetch<Customer>(`/customers/${id}/`, { method: "PATCH", body: JSON.stringify(input) }),
    onSuccess: (customer) => {
      queryClient.setQueryData(queryKeys.customer(id), customer);
      return Promise.all([
        invalidateCustomerData(queryClient),
        // Order cards show the customer's name.
        queryClient.invalidateQueries({ queryKey: queryKeys.orders }),
      ]);
    },
  });
}

export function useDeleteCustomer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/customers/${id}/`, { method: "DELETE" }),
    onSuccess: (_data, id) => {
      // Drop the deleted record first so its page does not refetch it and show a 404.
      queryClient.removeQueries({ queryKey: queryKeys.customer(id) });
      void invalidateCustomerData(queryClient);
    },
  });
}

export function useCustomerHistory(customerId: number) {
  return useQuery({
    queryKey: queryKeys.customerHistory(customerId),
    queryFn: () => apiFetch<HistoryEntry[]>(`/customers/${customerId}/history/`),
  });
}

// --- Attachments ---

export function useAttachments(customerId: number) {
  return useQuery({
    queryKey: queryKeys.attachments(customerId),
    queryFn: () => apiFetch<Attachment[]>(`/customers/${customerId}/attachments/`),
  });
}

export function useUploadAttachment(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const body = new FormData();
      body.append("file", file);
      return apiFetch<Attachment>(`/customers/${customerId}/attachments/`, {
        method: "POST",
        body,
      });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.attachments(customerId) }),
  });
}

export function useDeleteAttachment(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/attachments/${id}/`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.attachments(customerId) }),
  });
}

// --- Products ---

export function useProducts(category: ProductCategory | "" = "") {
  const filter = category ? `&category=${encodeURIComponent(category)}` : "";
  return useQuery({
    queryKey: [...queryKeys.products, category],
    queryFn: () => fetchAllPages<Product>(`/products/?${ALL}${filter}`),
  });
}

export type ProductInput = Pick<Product, "name" | "price" | "category" | "description">;

export function useSaveProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...input }: ProductInput & { id?: number }) =>
      apiFetch<Product>(id ? `/products/${id}/` : "/products/", {
        method: id ? "PATCH" : "POST",
        body: JSON.stringify(input),
      }),
    onSuccess: () => invalidateProductData(queryClient),
  });
}

export function useDeleteProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/products/${id}/`, { method: "DELETE" }),
    onSuccess: () => invalidateProductData(queryClient),
  });
}

// --- Orders ---

// `rangeQuery` is the date filter from pipeline/dateRange.ts ("" for all orders).
// The previous range stays on screen while a new one loads.
export function usePipelineOrders(rangeQuery: string) {
  return useQuery({
    queryKey: queryKeys.pipelineRange(rangeQuery),
    queryFn: () => fetchAllPages<Order>(`/orders/?${ALL}${rangeQuery ? `&${rangeQuery}` : ""}`),
    placeholderData: keepPreviousData,
  });
}

export function useCustomerOrders(customerId: number) {
  return useQuery({
    queryKey: queryKeys.customerOrders(customerId),
    queryFn: () => fetchAllPages<Order>(`/orders/?customer=${customerId}&${ALL}`),
  });
}

export function useCreateOrder(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { product: number; status: OrderStatus }) =>
      apiFetch<Order>("/orders/", {
        method: "POST",
        body: JSON.stringify({ ...input, customer: customerId }),
      }),
    onSuccess: () => invalidateOrders(queryClient),
  });
}

export function useDeleteOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/orders/${id}/`, { method: "DELETE" }),
    onSuccess: () => invalidateOrders(queryClient),
  });
}

type OrderList = { count: number; results: Order[] };

// Changes an order's status. The pipeline board updates immediately and rolls back
// if the server rejects the change. Every cached date range is updated, since the
// order may appear in several of them.
export function useChangeOrderStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: number; status: OrderStatus }) =>
      apiFetch<Order>(`/orders/${id}/`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onMutate: async ({ id, status }) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.pipeline });
      const previous = queryClient.getQueriesData<OrderList>({ queryKey: queryKeys.pipeline });
      queryClient.setQueriesData<OrderList>({ queryKey: queryKeys.pipeline }, (list) =>
        list ? { ...list, results: moveOrder(list.results, id, status) } : list,
      );
      return { previous };
    },
    onError: (_error, _variables, context) => {
      for (const [key, list] of context?.previous ?? []) {
        queryClient.setQueryData(key, list);
      }
    },
    onSettled: () => invalidateOrders(queryClient),
  });
}

// --- Timeline and email ---

export function useTimeline(customerId: number) {
  return useQuery({
    queryKey: queryKeys.timeline(customerId),
    queryFn: () => fetchAllPages<Activity>(`/activities/?customer=${customerId}&${ALL}`),
  });
}

export function useCreateActivity(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      kind: Activity["kind"];
      subject: string;
      body: string;
      due_at: string | null;
    }) =>
      apiFetch<Activity>("/activities/", {
        method: "POST",
        body: JSON.stringify({ ...input, customer: customerId }),
      }),
    onSuccess: () => invalidateTimeline(queryClient, customerId),
  });
}

export function useSetTaskCompleted(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, completed }: { id: number; completed: boolean }) =>
      apiFetch<Activity>(`/activities/${id}/`, {
        method: "PATCH",
        body: JSON.stringify({ completed }),
      }),
    onSuccess: () => invalidateTimeline(queryClient, customerId),
  });
}

export function useDeleteActivity(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/activities/${id}/`, { method: "DELETE" }),
    onSuccess: () => invalidateTimeline(queryClient, customerId),
  });
}

export function useEmailTemplates() {
  return useQuery({
    queryKey: queryKeys.emailTemplates,
    queryFn: () => apiFetch<EmailTemplate[]>("/email-templates/"),
    staleTime: 5 * 60_000,
  });
}

export function useSendEmail(customerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      template,
      ...input
    }: {
      template: number | null;
      subject: string;
      body: string;
    }) =>
      apiFetch<{ detail: string }>(`/customers/${customerId}/send-email/`, {
        method: "POST",
        // The API rejects a null template; leave the field out instead.
        body: JSON.stringify(template === null ? input : { ...input, template }),
      }),
    // The email is sent in the background, so the timeline entry may appear a moment later.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.timeline(customerId) }),
  });
}

// --- Invalidation helpers ---

type Client = ReturnType<typeof useQueryClient>;

export function invalidateOrders(queryClient: Client) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.orders }),
    queryClient.invalidateQueries({ queryKey: queryKeys.dashboard }),
    queryClient.invalidateQueries({ queryKey: queryKeys.analytics }),
  ]);
}

function invalidateCustomerData(queryClient: Client) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.customers }),
    queryClient.invalidateQueries({ queryKey: queryKeys.dashboard }),
    queryClient.invalidateQueries({ queryKey: queryKeys.analytics }),
  ]);
}

function invalidateProductData(queryClient: Client) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.products }),
    // Orders show product names, and analytics use product prices.
    invalidateOrders(queryClient),
  ]);
}

function invalidateTimeline(queryClient: Client, customerId: number) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: queryKeys.timeline(customerId) }),
    queryClient.invalidateQueries({ queryKey: queryKeys.dashboard }),
  ]);
}
