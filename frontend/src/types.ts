export type Role = "customer" | "merchant" | "admin";
export interface User {
  id: string;
  email: string;
  role: Role;
  status: string;
}
export interface Session {
  access_token: string;
  refresh_token: string;
  user: User;
  token_type: string;
}
export interface Category {
  id: number;
  name: string;
  commission_rate: string;
  parent_id: number | null;
}
export interface Product {
  id: string;
  merchant_id: string;
  category_id: number;
  title: string;
  description: string | null;
  price: string;
  status: string;
  rating_avg: string;
  reviews_count: number;
  images: { url: string; sort_order: number }[];
  attributes: Record<string, string>;
  commission_rate: string;
}
export interface ProductPage {
  items: Product[];
  total: number;
  limit: number;
  offset: number;
}
export interface Review {
  id: string;
  product_id: string;
  user_id: string;
  order_item_id: string;
  rating: number;
  comment: string | null;
  status: string;
  created_at: string;
}
export interface Address {
  id: string;
  city: string;
  street: string;
  house: string;
  apartment: string | null;
  postal_code: string | null;
  is_default: boolean;
}
export interface Cart {
  id: string;
  items: { id: string; product_id: string; quantity: number }[];
}
export interface OrderItem {
  id: string;
  order_id: string;
  product_id: string;
  merchant_id: string;
  product_title: string;
  quantity: number;
  price_at_purchase: string;
  item_status: string;
}
export interface Order {
  id: string;
  created_at: string;
  status: string;
  total_amount: string;
  currency: string;
  delivery_method: string;
  shipping_address: Address;
  items: OrderItem[];
  history: {
    id: string;
    status: string;
    changed_at: string;
    comment: string | null;
  }[];
}
export interface Intent {
  id: string;
  order_id: string;
  status: string;
  amount: string;
  currency: string;
  challenge_url: string;
  challenge_id: string;
  methods: string[];
}
export interface Merchant {
  id: string;
  user_id: string;
  store_name: string;
  legal_name: string;
  bin_iin: string;
  status: string;
  documents?: Document[];
}
export interface Document {
  id: string;
  doc_type: string;
  status: string;
  file_url: string;
  created_at: string;
}
export interface Inventory {
  stock_quantity: number;
  reserved_quantity: number;
}
export interface Transaction {
  id: string;
  type: string;
  amount: string;
  status: string;
  created_at: string;
  payment_id: string | null;
}
export interface Ledger {
  items: Transaction[];
  balance: string;
  currency: string;
}
export interface Fraud {
  id: string;
  payment_id: string | null;
  user_id: string | null;
  rule: string;
  score: number;
  status: string;
  created_at: string;
}
