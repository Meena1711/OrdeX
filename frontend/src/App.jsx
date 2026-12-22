import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Check,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  Download,
  Eye,
  EyeOff,
  FileText,
  History,
  Home,
  Layers,
  Lock,
  LogOut,
  Mail,
  Package,
  Pencil,
  Phone,
  Plus,
  PlusCircle,
  Save,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  User,
  Users,
} from "lucide-react";
import { api, authStore } from "./api";

const STATUS = {
  NEEDS_CLARIFICATION: ["Needs details", "warn"],
  READY_FOR_REVIEW: ["Ready to confirm", "info"],
  CONFIRMED: ["Confirmed", "ok"],
  VALID: ["OK", "ok"],
  AMBIGUOUS_MATCH: ["Choose product", "warn"],
  MISSING_UNIT: ["Unit missing", "warn"],
  MISSING_QUANTITY: ["Quantity missing", "warn"],
  INVALID_UNIT: ["Wrong unit", "bad"],
  NOT_IN_CATALOG: ["Not in catalog", "bad"],
  UNREADABLE: ["Unclear", "bad"],
};

const Badge = ({ status }) => {
  const [label, tone] = STATUS[status] || ["Not checked", "warn"];
  return <span className={`badge ${tone}`}>{label}</span>;
};

export default function App() {
  const [user, setUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [authMode, setAuthMode] = useState("signin");
  const [publicTab, setPublicTab] = useState("home");
  const [showPass, setShowPass] = useState(false);
  const [authForm, setAuthForm] = useState({ name: "", email: "", password: "" });

  const [page, setPage] = useState("home");
  const [orders, setOrders] = useState([]);
  const [activityLogs, setActivityLogs] = useState([]);
  const [activityQuery, setActivityQuery] = useState("");
  const [catalog, setCatalog] = useState([]);
  const [catalogQuery, setCatalogQuery] = useState("");
  const [showAddProduct, setShowAddProduct] = useState(false);
  const [newProd, setNewProd] = useState({
    sku: "",
    item_name: "",
    category: "Hex Bolt",
    material: "Mild Steel",
    grade: "4.6",
    size: "M10",
    length_mm: "",
    valid_units: "nos, box, kg",
    pieces_per_box_or_pkt: 100,
    common_nicknames: "",
  });
  const [customers, setCustomers] = useState([]);
  const [showAddCustomer, setShowAddCustomer] = useState(false);
  const [editingCustomerId, setEditingCustomerId] = useState(null);
  const [newCust, setNewCust] = useState({
    company: "",
    contact_person: "",
    city: "",
    preferred_language: "English",
  });
  const [historyQuery, setHistoryQuery] = useState("");
  const [refDate, setRefDate] = useState("");
  const [filter, setFilter] = useState("ALL");
  const [order, setOrder] = useState(null);
  const [dirty, setDirty] = useState(false);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [lang, setLang] = useState("Auto");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function run(label, task) {
    setBusy(label);
    setError("");
    try {
      await task();
    } catch (e) {
      if (!authStore.get()) {
        setUser(null);
      }
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  const refresh = async () => {
    setOrders((await api.listOrders()).orders);
    setCustomers(await api.getCustomers());
    setActivityLogs(await api.getActivity());
  };

  const loadWorkspace = async () => {
    await refresh();
    setCatalog(await api.getCatalog());
    setRefDate((await api.health()).reference_date);
  };

  useEffect(() => {
    (async () => {
      if (authStore.get()) {
        try {
          setUser(await api.me());
          await loadWorkspace();
        } catch {
          authStore.clear();
          setUser(null);
        }
      }
      setAuthReady(true);
    })();
  }, []);

  const handleAuth = (e) => {
    e.preventDefault();
    run(authMode === "signin" ? "Signing in" : "Creating account", async () => {
      const res =
        authMode === "signin"
          ? await api.signin({ email: authForm.email, password: authForm.password })
          : await api.signup(authForm);
      authStore.set(res.token);
      setUser(res.user);
      setAuthForm({ name: "", email: "", password: "" });
      await loadWorkspace();
    });
  };

  const handleSignout = () =>
    run("Signing out", async () => {
      try {
        await api.signout();
      } catch {
        // ignore
      }
      authStore.clear();
      setUser(null);
      setOrder(null);
      setOrders([]);
      setPage("home");
    });

  function go(next) {
    if (dirty && !window.confirm("Discard unsaved changes?")) return;
    setDirty(false);
    setError("");
    setPage(next);
  }

  function show(saved) {
    setOrder(saved);
    setDirty(false);
    setPage("review");
  }

  async function apply(saved) {
    show(saved);
    await refresh();
  }

  const change = (patch) => {
    setOrder({ ...order, ...patch });
    setDirty(true);
  };
  const changeItem = (index, patch) =>
    change({ items: order.items.map((it, i) => (i === index ? { ...it, ...patch } : it)) });

  const create = (e) => {
    e.preventDefault();
    run("Reading the order", async () => {
      const saved = await api.intakeOrder({ text, file, languageHint: lang });
      setText("");
      setFile(null);
      await apply(saved);
    });
  };

  const save = () =>
    run("Checking", async () =>
      apply(
        await api.updateOrder(order.order_id, {
          customer_name: order.customer_name,
          delivery_date: order.delivery_date || null,
          delivery_notes: order.delivery_notes || "",
          detected_language: order.detected_language,
          items: order.items.map((i) => ({
            line_id: i.line_id,
            sku: i.sku || null,
            raw_product_name: i.raw_product_name,
            quantity: i.quantity === "" || i.quantity == null ? null : Number(i.quantity),
            unit: i.unit || "",
            notes: i.notes || "",
          })),
        })
      )
    );

  const sendReply = (e) => {
    e.preventDefault();
    run("Updating the order", async () => {
      const saved = await api.followupOrder(order.order_id, reply);
      setReply("");
      await apply(saved);
    });
  };

  const remove = () =>
    window.confirm("Delete this order?") &&
    run("Deleting", async () => {
      await api.deleteOrder(order.order_id);
      setDirty(false);
      setPage("home");
      await refresh();
    });

  const count = (s) => orders.filter((o) => o.status === s).length;
  const shown = orders.filter((o) => filter === "ALL" || o.status === filter);

  if (!authReady) {
    return (
      <div className="auth-wrap">
        <p className="muted">Loading OrderDesk AI…</p>
      </div>
    );
  }

  if (!user) {
    const scrollToSection = (id, tab) => {
      setPublicTab(tab);
      document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
    };

    return (
      <div className="landing">
        <header className="landing-nav">
          <div className="landing-brand">
            <span className="hex" />
            <div>
              OrdeX
              <small>AN INTELLIGENT ORDER PROCESSING PLATFORM</small>
            </div>
          </div>
          <div className="landing-links">
            <button type="button" className={publicTab === "home" ? "on" : ""} onClick={() => scrollToSection("home-section", "home")}>Home</button>
            <button type="button" className={publicTab === "about" ? "on" : ""} onClick={() => scrollToSection("about-section", "about")}>About</button>
            <button type="button" className={publicTab === "contact" ? "on" : ""} onClick={() => scrollToSection("contact-section", "contact")}>Contact</button>
          </div>
        </header>

        <section id="home-section" className="hero-body" style={{ minHeight: "calc(100vh - 84px)" }}>
          <div>
            <div className="hero-eyebrow">An Intelligent Order Processing Platform</div>
            <h1 className="hero-title">
              OrdeX
              <span>Smarter Orders. Simpler Business.</span>
            </h1>
            <p className="hero-sub">
              Transforming business communication into smart, catalog-verified orders — from WhatsApp messages,
              handwritten notes, images, and PDF documents.
            </p>
            <div className="hero-features">
              <span className="hero-feat"><FileText size={16} /> Multi-Format Input</span>
              <span className="hero-feat"><Sparkles size={16} /> AI Extraction</span>
              <span className="hero-feat"><ShieldCheck size={16} /> Catalog Validation</span>
              <span className="hero-feat"><ClipboardCheck size={16} /> Human Review & CSV</span>
            </div>
          </div>

          <form className="login-card" onSubmit={handleAuth}>
            <div>
              <h2>{authMode === "signin" ? "Welcome Back!" : "Create Account"}</h2>
              <p className="login-sub">
                {authMode === "signin" ? "Sign in to access your OrdeX portal." : "Register your staff account to get started."}
              </p>
            </div>

            <div className="login-tabs">
              <button
                type="button"
                className={authMode === "signin" ? "on" : ""}
                onClick={() => {
                  setAuthMode("signin");
                  setError("");
                }}
              >
                Sign In
              </button>
              <button
                type="button"
                className={authMode === "signup" ? "on" : ""}
                onClick={() => {
                  setAuthMode("signup");
                  setError("");
                }}
              >
                Sign Up
              </button>
            </div>

            {error && <div className="alert" role="alert">{error}</div>}

            {authMode === "signup" && (
              <div className="input-icon">
                <User size={16} />
                <input
                  required
                  placeholder="Enter your full name"
                  value={authForm.name}
                  onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
                />
              </div>
            )}

            <div className="input-icon">
              <Mail size={16} />
              <input
                type="email"
                required
                placeholder="Enter your email"
                value={authForm.email}
                onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
              />
            </div>

            <div className="input-icon">
              <Lock size={16} />
              <input
                type={showPass ? "text" : "password"}
                required
                minLength={4}
                placeholder="Enter your password"
                value={authForm.password}
                onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              />
              <button type="button" className="eye-btn" onClick={() => setShowPass((v) => !v)} aria-label="Toggle password">
                {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>

            <button className="login-submit" disabled={!!busy}>
              {busy ? `${busy}…` : authMode === "signin" ? "Sign In →" : "Create Account →"}
            </button>

            <div style={{ textAlign: "center", fontSize: ".85rem", color: "var(--muted)" }}>
              {authMode === "signin" ? (
                <>
                  New here?{" "}
                  <button type="button" className="link" style={{ color: "#f97316" }} onClick={() => setAuthMode("signup")}>
                    Create an account
                  </button>
                </>
              ) : (
                <>
                  Already registered?{" "}
                  <button type="button" className="link" style={{ color: "#f97316" }} onClick={() => setAuthMode("signin")}>
                    Sign in
                  </button>
                </>
              )}
            </div>
          </form>
        </section>

        <section id="about-section" className="about-page">
          <div className="about-card">
            <h2>About OrderDesk AI</h2>
            <p style={{ fontWeight: 600, color: "#ea580c" }}>Transforming Business Communication into Smart Orders</p>
            <p>
              OrderDesk AI is an AI-powered Smart B2B Order Intake Assistant designed to simplify and improve the way
              businesses receive, understand, and manage customer orders.
            </p>
            <p>
              In today's business environment, customers send orders through different communication channels and formats,
              including text messages, WhatsApp conversations, images, handwritten notes, and PDF documents. Processing
              these orders manually can be time-consuming and may lead to incorrect product entries, quantity mistakes,
              missing information, and communication gaps.
            </p>
            <p>
              OrderDesk AI aims to solve these challenges by bringing intelligent automation into the order management process.
            </p>
          </div>

          <div className="about-card">
            <h2>What We Do</h2>
            <p>
              Our platform uses Artificial Intelligence to understand unstructured customer order information and convert it
              into clear, organized, and structured order records.
            </p>
            <p>
              Customers or business employees can submit order details through text messages or upload supported documents
              such as images and PDFs. The system extracts important information, including customer details, product names,
              quantities, units, delivery dates, and special instructions.
            </p>
            <p>
              The extracted information is then checked against the available product catalog to identify valid products,
              incorrect units, unknown items, and missing details.
            </p>
          </div>

          <div className="about-card">
            <h2>How Our Platform Works</h2>
            <div className="about-steps">
              <div className="about-step">
                <strong>1. Smart Order Input</strong>
                Accepts customer orders in different formats, including text messages, images, and PDF documents.
              </div>
              <div className="about-step">
                <strong>2. AI-Powered Information Extraction</strong>
                Uses AI to understand customer messages, handle common spelling mistakes and shorthand expressions, and extract relevant order information.
              </div>
              <div className="about-step">
                <strong>3. Product Catalog Validation</strong>
                Checks extracted product names and units against the available product catalog and highlights unknown or invalid entries.
              </div>
              <div className="about-step">
                <strong>4. Intelligent Clarification</strong>
                When important information is missing or unclear, the system asks a simple clarification question instead of making assumptions.
              </div>
              <div className="about-step">
                <strong>5. Order Review and Confirmation</strong>
                Allows users to review, edit, add, or remove order items before confirming the final order.
              </div>
            </div>
          </div>

          <div className="about-card">
            <h2>Why Choose OrderDesk AI?</h2>
            <ul style={{ margin: 0, paddingLeft: 20, color: "#334155", lineHeight: 1.8 }}>
              <li>Reduces manual order entry and repetitive work.</li>
              <li>Minimizes errors in product and quantity information.</li>
              <li>Supports different customer communication formats.</li>
              <li>Helps identify missing and incorrect order details.</li>
              <li>Makes order updates and corrections easier.</li>
              <li>Keeps human approval as an important part of the process.</li>
            </ul>
          </div>

          <div className="about-card">
            <h2>Our Vision</h2>
            <p>
              Our vision is to make business order processing smarter, faster, and more reliable through practical AI-powered automation.
            </p>
            <p>
              We believe technology should not only understand customer information but also transform that information into meaningful business actions.
            </p>
            <p>
              OrderDesk AI aims to help businesses save valuable time, improve order accuracy, and focus more on building better customer relationships.
            </p>
            <p style={{ fontWeight: 700, color: "var(--ink)", margin: 0 }}>
              OrderDesk AI – Smarter Orders. Simpler Business.
            </p>
          </div>
        </section>

        <section id="contact-section" className="about-page" style={{ marginTop: 0 }}>
          <div className="about-card">
            <h2>Contact Us</h2>
            <p>Have questions about OrdeX / OrderDesk AI or need help with your order desk setup? Reach out to our team.</p>
            <div className="about-steps" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
              <div className="about-step">
                <strong><Mail size={15} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Email</strong>
                techtitans@gmail.com
              </div>
              <div className="about-step">
                <strong><Phone size={15} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Phone</strong>
                +91 98765 43210
              </div>
            </div>
            <div style={{ marginTop: 18 }}>
              <button type="button" className="login-submit" onClick={() => scrollToSection("home-section", "home")}>
                ↑ Back to Top / Sign In
              </button>
            </div>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="logo"><span className="hex" />OrdeX</div>
        <nav>
          <button className={page === "home" ? "on" : ""} onClick={() => go("home")}><Home size={17} /> Home</button>
          <button className={page === "new" ? "on" : ""} onClick={() => go("new")}><PlusCircle size={17} /> New order</button>
          {order && (
            <button className={page === "review" ? "on" : ""} onClick={() => setPage("review")}><ClipboardCheck size={17} /> Review</button>
          )}
          <button className={page === "catalog" ? "on" : ""} onClick={() => go("catalog")}><Package size={17} /> Catalog</button>
          <button className={page === "customers" ? "on" : ""} onClick={() => go("customers")}><Users size={17} /> Customers</button>
          <button className={page === "history" ? "on" : ""} onClick={() => go("history")}><History size={17} /> History</button>
          <button className={page === "activity" ? "on" : ""} onClick={() => go("activity")}><Activity size={17} /> Activity</button>
        </nav>

        <div className="user-box">
          <div className="user-name">{user.name}</div>
          <div className="user-email">{user.email}</div>
          <button
            type="button"
            className="signout-btn"
            onClick={handleSignout}
          >
            <LogOut size={15} /> Sign out
          </button>
        </div>
      </aside>

      <main>
        {error && <div className="alert" role="alert">{error}</div>}
        {busy && <div className="loading" role="status">{busy}…</div>}

        {page === "home" && (
          <>
            <header>
              <h1>Orders</h1>
            </header>
            <div className="stats">
              {[
                ["ALL", "All orders", orders.length, "stat-all", <Layers size={18} />],
                ["NEEDS_CLARIFICATION", "Needs details", count("NEEDS_CLARIFICATION"), "stat-warn", <AlertTriangle size={18} />],
                ["READY_FOR_REVIEW", "Ready to confirm", count("READY_FOR_REVIEW"), "stat-info", <ClipboardCheck size={18} />],
                ["CONFIRMED", "Confirmed", count("CONFIRMED"), "stat-ok", <CheckCircle2 size={18} />],
              ].map(([key, label, n, tone, icon]) => (
                <button key={key} className={`${tone} ${filter === key ? "on" : ""}`} onClick={() => setFilter(key)}>
                  <div className="stat-top"><strong>{n}</strong><span className="stat-ico">{icon}</span></div>
                  {label}
                </button>
              ))}
            </div>
            <section className="panel list">
              {!shown.length && <p className="muted">No orders here yet.</p>}
              {shown.map((o) => (
                <button key={o.order_id} onClick={() => show(o)}>
                  <span>
                    <strong>{o.customer_name || "Customer not given"}</strong>
                    <small>{o.order_id}, {o.items.length} items, due {o.delivery_date || "not set"}</small>
                  </span>
                  <Badge status={o.status} />
                </button>
              ))}
            </section>
          </>
        )}

        {page === "new" && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>New order</h1>
              </div>
            </header>
            <form className="panel" onSubmit={create}>
              <label>Customer message
                <textarea rows="7" value={text} onChange={(e) => setText(e.target.value)}
                  placeholder="bhai 50 nos hex bolt M10, 20 washer, kal tak bhej dena" />
              </label>
              <label>Photo or PDF
                <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf"
                  onChange={(e) => setFile(e.target.files[0] || null)} />
              </label>
              <label>Language
                <select value={lang} onChange={(e) => setLang(e.target.value)}>
                  {["Auto", "English", "Hindi", "Telugu"].map((l) => <option key={l}>{l}</option>)}
                </select>
              </label>
              <button className="primary" disabled={!!busy || (!text.trim() && !file)}>Process order</button>
            </form>
          </>
        )}

        {page === "review" && order && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>{order.order_id}</h1>
              </div>
              <Badge status={order.status} />
            </header>

            {order.clarification_question && (
              <div className="ask">
                <p><AlertTriangle size={16} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />{order.clarification_question}</p>
                <button onClick={() => run("Copying", () => navigator.clipboard.writeText(order.clarification_question))}>
                  <Copy size={15} /> Copy message
                </button>
              </div>
            )}

            <section className="panel fields">
              <label>Customer
                <input list="customers" value={order.customer_name || ""}
                  onChange={(e) => change({ customer_name: e.target.value })} />
                <datalist id="customers">
                  {customers.map((c) => <option key={c.customer_id} value={c.company} />)}
                </datalist>
              </label>
              <label>Delivery date
                <input type="date" value={order.delivery_date || ""}
                  onChange={(e) => change({ delivery_date: e.target.value })} />
              </label>
              <label className="wide">Delivery notes
                <input value={order.delivery_notes || ""}
                  onChange={(e) => change({ delivery_notes: e.target.value })} />
              </label>
            </section>

            <section className="panel">
              {order.items.map((it, i) => (
                <div className="item" key={it.line_id}>
                  <label className="name">Product
                    <input value={it.raw_product_name}
                      onChange={(e) => changeItem(i, { raw_product_name: e.target.value, sku: null })} />
                  </label>
                  <label>Quantity
                    <input type="number" min="0" step="any" value={it.quantity ?? ""}
                      onChange={(e) => changeItem(i, { quantity: e.target.value })} />
                  </label>
                  <label>Unit
                    <input value={it.unit || ""} placeholder={it.valid_units?.join("/")}
                      onChange={(e) => changeItem(i, { unit: e.target.value })} />
                  </label>
                  <label>Size
                    <input value={it.size || ""} placeholder="e.g. M10"
                      onChange={(e) => {
                        const val = e.target.value;
                        const base = it.raw_product_name || "";
                        changeItem(i, { size: val, sku: null, raw_product_name: val ? `${base} ${val}`.trim() : base });
                      }} />
                  </label>
                  <label>Length (mm)
                    <input type="number" min="0" value={it.length_mm ?? ""} placeholder="e.g. 50"
                      onChange={(e) => {
                        const val = e.target.value;
                        const base = it.raw_product_name || "";
                        changeItem(i, { length_mm: val ? Number(val) : null, sku: null, raw_product_name: val ? `${base} ${val}mm`.trim() : base });
                      }} />
                  </label>
                  <label>Material
                    <select value={it.material || ""}
                      onChange={(e) => {
                        const val = e.target.value;
                        const matTag = val === "Mild Steel" ? "MS" : val === "Carbon Steel" ? "HT" : val === "Stainless Steel" ? "SS304" : val;
                        const cleaned = (it.raw_product_name || "").replace(/\b(MS|HT|SS|SS304|Mild Steel|Carbon Steel|Stainless Steel)\b/gi, "").trim();
                        changeItem(i, { material: val, sku: null, raw_product_name: matTag ? `${cleaned} ${matTag}`.trim() : cleaned });
                      }}>
                      <option value="">Select material</option>
                      <option value="Mild Steel">Mild Steel (MS)</option>
                      <option value="Carbon Steel">Carbon Steel (HT)</option>
                      <option value="Stainless Steel">Stainless Steel (SS304)</option>
                    </select>
                  </label>
                  <label className="wide">Notes
                    <input value={it.notes || ""} onChange={(e) => changeItem(i, { notes: e.target.value })} />
                  </label>
                  <div className="meta">
                    <Badge status={it.status} />
                    <small>{it.status === "VALID" ? it.product_name : it.issue}</small>
                    <button className="link" onClick={() => change({ items: order.items.filter((_, n) => n !== i) })}>
                      Remove
                    </button>
                  </div>
                  {it.status === "AMBIGUOUS_MATCH" && (
                    <select className="wide" value="" onChange={(e) => {
                      const p = it.candidates.find((c) => c.sku === e.target.value);
                      changeItem(i, { sku: p.sku, raw_product_name: p.item_name });
                    }}>
                      <option value="" disabled>Choose the exact product</option>
                      {it.candidates.map((c) => <option key={c.sku} value={c.sku}>{c.item_name}</option>)}
                    </select>
                  )}
                </div>
              ))}
              <button onClick={() => change({
                items: [...order.items, { line_id: `N${Date.now()}`, raw_product_name: "", quantity: "", unit: "" }],
              })}>Add item</button>
            </section>

            <div className="actions">
              {dirty ? (
                <button className="primary" onClick={save} disabled={!!busy}><Save size={16} /> Save changes</button>
              ) : order.status === "CONFIRMED" ? (
                <a className="primary" href={api.exportCsvUrl(order.order_id)} download><Download size={16} /> Export CSV</a>
              ) : (
                <button className="primary" disabled={!!busy || order.status !== "READY_FOR_REVIEW"}
                  onClick={() => run("Confirming", async () => apply(await api.confirmOrder(order.order_id)))}>
                  <Check size={16} /> Confirm order
                </button>
              )}
              <button className="link" onClick={remove}><Trash2 size={15} /> Delete order</button>
            </div>

            <form className="panel" onSubmit={sendReply}>
              <label>Customer follow-up
                <input value={reply} onChange={(e) => setReply(e.target.value)}
                  placeholder="washer 30 kar do" />
              </label>
              <button disabled={!!busy || dirty || !reply.trim()}><Send size={15} /> Update order</button>
              <details>
                <summary>Message history</summary>
                {(order.messages || []).map((m, i) => (
                  <p key={i} className={`msg ${m.role}`}>{m.text}</p>
                ))}
              </details>
            </form>
          </>
        )}

        {page === "catalog" && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>Catalog</h1>
              </div>
              <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
                <input
                  className="search"
                  placeholder="Search SKU, product, nickname..."
                  value={catalogQuery}
                  onChange={(e) => setCatalogQuery(e.target.value)}
                />
                <button className="primary btn-same" onClick={() => setShowAddProduct((v) => !v)}>
                  {showAddProduct ? "Cancel" : <><Plus size={16} /> Add product</>}
                </button>
              </div>
            </header>

            {showAddProduct && (
              <form
                className="panel fields"
                onSubmit={(e) => {
                  e.preventDefault();
                  run("Adding product", async () => {
                    const created = await api.addCatalogProduct({
                      ...newProd,
                      length_mm: newProd.length_mm ? Number(newProd.length_mm) : null,
                      pieces_per_box_or_pkt: Number(newProd.pieces_per_box_or_pkt) || 100,
                      valid_units: newProd.valid_units.split(",").map((s) => s.trim()).filter(Boolean),
                      common_nicknames: newProd.common_nicknames.split(",").map((s) => s.trim()).filter(Boolean),
                    });
                    setCatalog((prev) => [...prev, created]);
                    setShowAddProduct(false);
                    setNewProd({
                      sku: "",
                      item_name: "",
                      category: "Hex Bolt",
                      material: "Mild Steel",
                      grade: "4.6",
                      size: "M10",
                      length_mm: "",
                      valid_units: "nos, box, kg",
                      pieces_per_box_or_pkt: 100,
                      common_nicknames: "",
                    });
                  });
                }}
              >
                <label>SKU *
                  <input required placeholder="e.g. HB-MS-M14-60" value={newProd.sku}
                    onChange={(e) => setNewProd({ ...newProd, sku: e.target.value })} />
                </label>
                <label>Product Name *
                  <input required placeholder="e.g. Hex Bolt M14 x 60 mm MS 4.6" value={newProd.item_name}
                    onChange={(e) => setNewProd({ ...newProd, item_name: e.target.value })} />
                </label>
                <label>Category
                  <input value={newProd.category}
                    onChange={(e) => setNewProd({ ...newProd, category: e.target.value })} />
                </label>
                <label>Material
                  <input value={newProd.material}
                    onChange={(e) => setNewProd({ ...newProd, material: e.target.value })} />
                </label>
                <label>Grade
                  <input value={newProd.grade}
                    onChange={(e) => setNewProd({ ...newProd, grade: e.target.value })} />
                </label>
                <label>Size
                  <input value={newProd.size}
                    onChange={(e) => setNewProd({ ...newProd, size: e.target.value })} />
                </label>
                <label>Length (mm)
                  <input type="number" placeholder="Optional" value={newProd.length_mm}
                    onChange={(e) => setNewProd({ ...newProd, length_mm: e.target.value })} />
                </label>
                <label>Pcs per Box/Pkt
                  <input type="number" min="1" value={newProd.pieces_per_box_or_pkt}
                    onChange={(e) => setNewProd({ ...newProd, pieces_per_box_or_pkt: e.target.value })} />
                </label>
                <label>Valid Units (comma-separated)
                  <input value={newProd.valid_units} placeholder="nos, box, kg"
                    onChange={(e) => setNewProd({ ...newProd, valid_units: e.target.value })} />
                </label>
                <label>Nicknames (comma-separated)
                  <input value={newProd.common_nicknames} placeholder="hex bolt, shatkon bolt"
                    onChange={(e) => setNewProd({ ...newProd, common_nicknames: e.target.value })} />
                </label>
                <div className="wide">
                  <button className="primary" disabled={!!busy}>Save to catalog</button>
                </div>
              </form>
            )}
            <section className="panel table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>SKU</th>
                    <th>Product</th>
                    <th>Material</th>
                    <th>Units</th>
                    <th>Pcs/Box</th>
                    <th>Nicknames</th>
                  </tr>
                </thead>
                <tbody>
                  {catalog
                    .filter((p) => {
                      const q = catalogQuery.trim().toLowerCase();
                      if (!q) return true;
                      return (
                        p.sku.toLowerCase().includes(q) ||
                        p.item_name.toLowerCase().includes(q) ||
                        p.category.toLowerCase().includes(q) ||
                        (p.common_nicknames || []).some((n) => n.toLowerCase().includes(q))
                      );
                    })
                    .map((p) => (
                      <tr key={p.sku}>
                        <td><strong>{p.sku}</strong></td>
                        <td>{p.item_name}</td>
                        <td>{p.material}{p.grade ? ` (${p.grade})` : ""}</td>
                        <td>{(p.valid_units || []).join(" | ")}</td>
                        <td>{p.pieces_per_box_or_pkt}</td>
                        <td className="muted">{(p.common_nicknames || []).join(", ")}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </section>
          </>
        )}

        {page === "customers" && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>Customers</h1>
              </div>
              <button
                className="primary btn-same"
                onClick={() => {
                  if (showAddCustomer) {
                    setShowAddCustomer(false);
                    setEditingCustomerId(null);
                  } else {
                    setEditingCustomerId(null);
                    setNewCust({ company: "", contact_person: "", city: "", preferred_language: "English" });
                    setShowAddCustomer(true);
                  }
                }}
              >
                {showAddCustomer ? "Cancel" : <><Plus size={16} /> Add customer</>}
              </button>
            </header>

            {showAddCustomer && (
              <form
                className="panel fields"
                onSubmit={(e) => {
                  e.preventDefault();
                  run(editingCustomerId ? "Updating customer" : "Adding customer", async () => {
                    if (editingCustomerId) {
                      const updated = await api.updateCustomer(editingCustomerId, newCust);
                      setCustomers((prev) =>
                        prev.map((c) => (c.customer_id === updated.customer_id ? updated : c))
                      );
                    } else {
                      const created = await api.addCustomer(newCust);
                      setCustomers((prev) =>
                        prev.some((c) => c.customer_id === created.customer_id) ? prev : [...prev, created]
                      );
                    }
                    setShowAddCustomer(false);
                    setEditingCustomerId(null);
                    setNewCust({
                      company: "",
                      contact_person: "",
                      city: "",
                      preferred_language: "English",
                    });
                  });
                }}
              >
                <label>Company / Customer Name *
                  <input required placeholder="e.g. Shiva Enterprises" value={newCust.company}
                    onChange={(e) => setNewCust({ ...newCust, company: e.target.value })} />
                </label>
                <label>Contact Person
                  <input placeholder="e.g. Shiva" value={newCust.contact_person}
                    onChange={(e) => setNewCust({ ...newCust, contact_person: e.target.value })} />
                </label>
                <label>City
                  <input placeholder="e.g. Hyderabad" value={newCust.city}
                    onChange={(e) => setNewCust({ ...newCust, city: e.target.value })} />
                </label>
                <label>Preferred Language
                  <select value={newCust.preferred_language}
                    onChange={(e) => setNewCust({ ...newCust, preferred_language: e.target.value })}>
                    {["English", "Hindi", "Telugu"].map((l) => <option key={l}>{l}</option>)}
                  </select>
                </label>
                <div className="wide" style={{ display: "flex", gap: "10px" }}>
                  <button className="primary" disabled={!!busy}>
                    {editingCustomerId ? "Update customer" : "Save customer"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowAddCustomer(false);
                      setEditingCustomerId(null);
                    }}
                  >
                    Back
                  </button>
                </div>
              </form>
            )}

            <section className="panel table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Company</th>
                    <th>Contact</th>
                    <th>City</th>
                    <th>Language</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {customers.map((c) => (
                    <tr key={c.customer_id}>
                      <td><strong>{c.customer_id}</strong></td>
                      <td>{c.company}</td>
                      <td>{c.contact_person}</td>
                      <td>{c.city}</td>
                      <td><span className="badge info">{c.preferred_language}</span></td>
                      <td>
                        <button
                          className="btn-same"
                          onClick={() => {
                            setEditingCustomerId(c.customer_id);
                            setNewCust({
                              company: c.company || "",
                              contact_person: c.contact_person || "",
                              city: c.city || "",
                              preferred_language: c.preferred_language || "English",
                            });
                            setShowAddCustomer(true);
                          }}
                        >
                          <Pencil size={14} /> Edit
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        )}

        {page === "history" && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>Confirmed Order History</h1>
              </div>
              <input
                className="search"
                placeholder="Search order ID or customer..."
                value={historyQuery}
                onChange={(e) => setHistoryQuery(e.target.value)}
              />
            </header>
            <section className="panel table-wrap">
              {orders.filter((o) => o.status === "CONFIRMED").length === 0 ? (
                <p className="muted" style={{ padding: "18px" }}>No confirmed orders yet. Confirm an order from Review to see it here.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Order ID</th>
                      <th>Customer</th>
                      <th>Items</th>
                      <th>Delivery Date</th>
                      <th>Confirmed On</th>
                      <th>Export</th>
                    </tr>
                  </thead>
                  <tbody>
                    {orders
                      .filter((o) => o.status === "CONFIRMED")
                      .filter((o) => {
                        const q = historyQuery.trim().toLowerCase();
                        if (!q) return true;
                        return (
                          o.order_id.toLowerCase().includes(q) ||
                          (o.customer_name || "").toLowerCase().includes(q)
                        );
                      })
                      .map((o) => (
                        <tr key={o.order_id}>
                          <td>
                            <button className="link" style={{ color: "var(--accent)", padding: 0 }} onClick={() => show(o)}>
                              <strong>{o.order_id}</strong>
                            </button>
                          </td>
                          <td>{o.customer_name}</td>
                          <td>{o.items.length} items</td>
                          <td>{o.delivery_date || "—"}</td>
                          <td>{(o.confirmed_at || o.updated_at || "").slice(0, 10)}</td>
                          <td>
                            <a className="primary btn-same" href={api.exportCsvUrl(o.order_id)} download>
                              <Download size={15} /> Export CSV
                            </a>
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              )}
            </section>
          </>
        )}

        {page === "activity" && (
          <>
            <header>
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <button className="btn-same" onClick={() => go("home")}><ArrowLeft size={16} /> Back</button>
                <h1>Activity log</h1>
              </div>
              <input
                className="search"
                placeholder="Search user, action, or ID…"
                value={activityQuery}
                onChange={(e) => setActivityQuery(e.target.value)}
              />
            </header>
            <section className="panel table-wrap">
              {activityLogs.length === 0 ? (
                <p className="muted" style={{ padding: "18px" }}>No activity recorded yet.</p>
              ) : (
                <table className="table">
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>User</th>
                      <th>Action</th>
                      <th>Target</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activityLogs
                      .filter((l) => {
                        const q = activityQuery.trim().toLowerCase();
                        if (!q) return true;
                        return (
                          (l.actor_name || "").toLowerCase().includes(q) ||
                          (l.action || "").toLowerCase().includes(q) ||
                          (l.target_id || "").toLowerCase().includes(q) ||
                          (l.details || "").toLowerCase().includes(q)
                        );
                      })
                      .map((l) => (
                        <tr key={l.log_id}>
                          <td style={{ whiteSpace: "nowrap" }}>
                            {(l.timestamp || "").replace("T", " ").slice(0, 19)}
                          </td>
                          <td>{l.actor_name}</td>
                          <td><span className="badge info">{l.action}</span></td>
                          <td><strong>{l.target_id}</strong></td>
                          <td className="muted">{l.details}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}