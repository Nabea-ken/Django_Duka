/*
POS page JavaScript — USB scanner, camera, discount/VAT, cash checkout, M-Pesa STK poll.
*/

let cart = [];

function formatMoney(value) {
  return Number(value).toFixed(2);
}

function currencyLabel() {
  return window.MYDUKA?.currencyLabel || "KES";
}

function showScanError(message) {
  const el = document.getElementById("scanError");
  if (!el) return;
  el.textContent = message;
  el.classList.remove("d-none");
}

function clearScanError() {
  const el = document.getElementById("scanError");
  if (!el) return;
  el.textContent = "";
  el.classList.add("d-none");
}

function cartLineSubtotal() {
  return cart.reduce((sum, item) => sum + item.subtotal, 0);
}

function computeTotals() {
  const subtotal = cartLineSubtotal();
  const discountType = document.getElementById("discountType")?.value || "amount";
  const discountRaw = Number(document.getElementById("discountValue")?.value || 0);
  let discount = discountType === "percent" ? (subtotal * discountRaw) / 100 : discountRaw;
  if (discount > subtotal) discount = subtotal;
  if (discount < 0) discount = 0;
  const taxable = Math.max(0, subtotal - discount);
  const vatPercent = Number(window.MYDUKA?.vatPercent || 0);
  const vat = (taxable * vatPercent) / 100;
  const total = taxable + vat;
  return { subtotal, discount, vat, total };
}

function discountPayload() {
  const discountType = document.getElementById("discountType")?.value || "amount";
  const discountRaw = Number(document.getElementById("discountValue")?.value || 0);
  if (discountType === "percent") {
    return { discount_amount: "0", discount_percent: String(discountRaw) };
  }
  return { discount_amount: String(discountRaw), discount_percent: null };
}

function renderCart() {
  const body = document.getElementById("cartBody");
  const totalEl = document.getElementById("cartTotal");
  const changePreview = document.getElementById("changePreview");
  const discountPreview = document.getElementById("discountPreview");
  const vatPreview = document.getElementById("vatPreview");

  if (!cart.length) {
    body.innerHTML = `
      <tr>
        <td colspan="5" class="text-muted">No items yet. Scan a barcode to add products.</td>
      </tr>
    `;
    totalEl.textContent = "0.00";
    if (discountPreview) discountPreview.textContent = "0.00";
    if (vatPreview) vatPreview.textContent = "0.00";
    return;
  }

  body.innerHTML = cart
    .map((item, idx) => {
      return `
        <tr>
          <td>
            <div class="fw-semibold">${item.name}</div>
            <div class="text-muted small">${item.barcode}</div>
          </td>
          <td class="text-end">${currencyLabel()} ${formatMoney(item.unitPrice)}</td>
          <td class="text-end">
            <input
              class="form-control form-control-sm text-end"
              type="number"
              min="1"
              value="${item.qty}"
              data-idx="${idx}"
              data-action="qty"
            />
          </td>
          <td class="text-end">${currencyLabel()} ${formatMoney(item.subtotal)}</td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-danger" data-idx="${idx}" data-action="remove">X</button>
          </td>
        </tr>
      `;
    })
    .join("");

  const totals = computeTotals();
  totalEl.textContent = formatMoney(totals.total);
  if (discountPreview) discountPreview.textContent = formatMoney(totals.discount);
  if (vatPreview) vatPreview.textContent = formatMoney(totals.vat);
  if (changePreview) {
    const amountPaidInput = document.getElementById("amountPaid");
    const paid = Number(amountPaidInput?.value || 0);
    changePreview.textContent = formatMoney(Math.max(0, paid - totals.total));
  }
}

function showLowStock(product) {
  const banner = document.getElementById("lowStockBanner");
  if (!banner) return;
  if (product.low_stock) {
    banner.textContent = `Low stock: ${product.name} — available ${product.available_stock} (reorder at ${product.reorder_level}).`;
    banner.classList.remove("d-none");
  }
}

function upsertCartItem(product) {
  clearScanError();
  showLowStock(product);
  const unitPrice = Number(product.selling_price);
  const existing = cart.find((x) => x.productId === product.id);
  if (existing) {
    existing.qty += 1;
    existing.subtotal = existing.qty * existing.unitPrice;
  } else {
    cart.push({
      productId: product.id,
      barcode: product.barcode,
      name: product.name,
      unitPrice,
      qty: 1,
      subtotal: unitPrice,
    });
  }
  renderCart();
}

async function lookupBarcode(barcode) {
  const url = new URL(window.MYDUKA.productLookupUrl, window.location.origin);
  url.searchParams.set("barcode", barcode);
  const res = await fetch(url.toString(), { headers: { "X-Requested-With": "fetch" } });
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json()
    : { ok: false, error: `HTTP ${res.status}` };
  if (!res.ok || !data.ok) {
    throw new Error(data.error || "Lookup failed");
  }
  return data.product;
}

async function searchProducts(query) {
  const url = new URL(window.MYDUKA.productSearchUrl, window.location.origin);
  url.searchParams.set("q", query);
  const res = await fetch(url.toString(), { headers: { "X-Requested-With": "fetch" } });
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json()
    : { ok: false, error: `HTTP ${res.status}` };
  if (!res.ok || !data.ok) {
    throw new Error(data.error || "Search failed");
  }
  return data.products || [];
}

async function handleScannedBarcode(barcode) {
  if (!barcode) return;
  try {
    const product = await lookupBarcode(barcode);
    upsertCartItem(product);
  } catch (err) {
    showScanError(`Barcode ${barcode}: ${err.message}`);
    document.getElementById("barcodeInput")?.focus();
  }
}

function wireUsbScannerInput() {
  const input = document.getElementById("barcodeInput");
  input.focus();
  input.addEventListener("blur", () => {
    setTimeout(() => {
      const active = document.activeElement;
      if (!active) return;
      if (
        active !== document.body &&
        (active.tagName === "INPUT" ||
          active.tagName === "SELECT" ||
          active.tagName === "TEXTAREA" ||
          active.tagName === "BUTTON" ||
          active.isContentEditable)
      ) {
        return;
      }
      input.focus();
    }, 50);
  });

  input.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const barcode = input.value.trim();
    input.value = "";
    await handleScannedBarcode(barcode);
  });
}

function wireManualProductAdd() {
  const input = document.getElementById("productSearchInput");
  const list = document.getElementById("productSearchList");
  const addBtn = document.getElementById("addSelectedProductBtn");
  const labelToProduct = new Map();
  let searchTimer = null;

  function renderOptions(products) {
    labelToProduct.clear();
    list.innerHTML = products
      .map((p) => {
        const label = `${p.name} (${p.barcode})`;
        labelToProduct.set(label, p);
        return `<option value="${label}"></option>`;
      })
      .join("");
  }

  async function runSearch() {
    const q = input.value.trim();
    if (q.length < 2) {
      list.innerHTML = "";
      labelToProduct.clear();
      return;
    }
    try {
      const products = await searchProducts(q);
      renderOptions(products);
    } catch (err) {
      console.error(err);
    }
  }

  async function addSelected() {
    const typed = input.value.trim();
    if (!typed) return;
    const selected = labelToProduct.get(typed);
    if (!selected) {
      alert("Select a product from suggestions, then click Add Item.");
      return;
    }
    upsertCartItem(selected);
    input.value = "";
    list.innerHTML = "";
    labelToProduct.clear();
  }

  input.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runSearch, 200);
  });
  input.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    await addSelected();
  });
  addBtn.addEventListener("click", addSelected);
}

function wireCartEvents() {
  const body = document.getElementById("cartBody");
  body.addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    const action = btn.dataset.action;
    const idx = Number(btn.dataset.idx);
    if (action === "remove") {
      cart.splice(idx, 1);
      renderCart();
    }
  });

  body.addEventListener("change", (e) => {
    const input = e.target.closest("input");
    if (!input) return;
    if (input.dataset.action !== "qty") return;
    const idx = Number(input.dataset.idx);
    const qty = Math.max(1, Number(input.value || 1));
    cart[idx].qty = qty;
    cart[idx].subtotal = qty * cart[idx].unitPrice;
    renderCart();
  });

  document.getElementById("discountType")?.addEventListener("change", renderCart);
  document.getElementById("discountValue")?.addEventListener("input", renderCart);
}

function wireCameraScanner() {
  const startBtn = document.getElementById("startCameraScanBtn");
  const stopBtn = document.getElementById("stopCameraScanBtn");
  const targetId = "cameraScanner";
  let scanner = null;

  async function start() {
    if (scanner) return;
    scanner = new Html5Qrcode(targetId);
    startBtn.classList.add("d-none");
    stopBtn.classList.remove("d-none");
    try {
      await scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 250, height: 250 } },
        async (decodedText) => {
          await handleScannedBarcode(decodedText.trim());
        }
      );
    } catch (err) {
      alert(`Camera error: ${err.message || err}`);
      await stop();
    }
  }

  async function stop() {
    if (!scanner) return;
    try {
      await scanner.stop();
      await scanner.clear();
    } finally {
      scanner = null;
      stopBtn.classList.add("d-none");
      startBtn.classList.remove("d-none");
    }
  }

  startBtn.addEventListener("click", start);
  stopBtn.addEventListener("click", stop);
}

async function postJson(url, body) {
  const csrfToken = document.cookie
    .split(";")
    .map((x) => x.trim())
    .find((x) => x.startsWith("csrftoken="))
    ?.split("=")[1];

  const res = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "fetch",
      ...(csrfToken ? { "X-CSRFToken": decodeURIComponent(csrfToken) } : {}),
    },
    body: JSON.stringify(body),
  });
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json()
    : { ok: false, error: `HTTP ${res.status}` };
  if (!res.ok || !data.ok) {
    throw new Error(data.error || "Request failed");
  }
  return data;
}

function showSaleResult(sale) {
  document.getElementById("receiptNumber").textContent = sale.receipt_number;
  document.getElementById("receiptTotal").textContent = sale.total_amount;
  document.getElementById("receiptPaid").textContent = sale.amount_paid;
  document.getElementById("receiptChange").textContent = sale.change_given;
  document.getElementById("receiptMethod").textContent = sale.payment_method;
  const link = document.getElementById("receiptLink");
  if (sale.receipt_url) {
    link.href = sale.receipt_url;
    window.open(sale.receipt_url, "_blank", "noopener,width=480,height=720");
  }
  document.getElementById("receiptCard").classList.remove("d-none");
  cart = [];
  document.getElementById("amountPaid").value = "";
  document.getElementById("discountValue").value = "0";
  renderCart();
}

function wirePaymentMethodUi() {
  const method = document.getElementById("paymentMethod");
  const phoneWrap = document.getElementById("mpesaPhoneWrap");
  const amountWrap = document.getElementById("amountPaidWrap");
  const changeWrap = document.getElementById("changeWrap");

  function sync() {
    const isMpesa = method.value === "mpesa";
    const stk = Boolean(window.MYDUKA?.mpesaEnabled);
    phoneWrap?.classList.toggle("d-none", !(isMpesa && stk));
    amountWrap?.classList.toggle("d-none", isMpesa && stk);
    changeWrap?.classList.toggle("d-none", isMpesa && stk);
  }
  method.addEventListener("change", sync);
  sync();
}

async function pollMpesa(paymentId) {
  const statusEl = document.getElementById("mpesaStatus");
  statusEl.classList.remove("d-none");
  const urlTemplate = window.MYDUKA.mpesaStatusUrlTemplate;
  const url = urlTemplate.replace("{id}", String(paymentId));
  for (let i = 0; i < 40; i++) {
    const res = await fetch(url, { headers: { "X-Requested-With": "fetch" } });
    const data = await res.json();
    statusEl.textContent = `M-Pesa: ${data.status}${data.result_desc ? " — " + data.result_desc : ""}`;
    if (data.status === "success" && data.sale) {
      showSaleResult(data.sale);
      return;
    }
    if (data.status === "failed") {
      throw new Error(data.result_desc || "M-Pesa payment failed");
    }
    await new Promise((r) => setTimeout(r, 2000));
  }
  throw new Error("Timed out waiting for M-Pesa confirmation");
}

function wireCheckout() {
  const amountPaidInput = document.getElementById("amountPaid");
  const paymentMethodSelect = document.getElementById("paymentMethod");
  const completeSaleBtn = document.getElementById("completeSaleBtn");
  const errorBox = document.getElementById("checkoutError");
  const statusEl = document.getElementById("mpesaStatus");

  amountPaidInput.addEventListener("input", renderCart);

  completeSaleBtn.addEventListener("click", async () => {
    errorBox.classList.add("d-none");
    errorBox.textContent = "";
    statusEl.classList.add("d-none");

    if (!cart.length) {
      errorBox.textContent = "Cart is empty.";
      errorBox.classList.remove("d-none");
      return;
    }

    const items = cart.map((item) => ({
      product_id: item.productId,
      qty: item.qty,
    }));
    const payment_method = paymentMethodSelect.value;
    const disc = discountPayload();

    completeSaleBtn.disabled = true;
    completeSaleBtn.textContent = "Processing...";

    try {
      if (payment_method === "mpesa") {
        if (window.MYDUKA.mpesaEnabled) {
          const phone = document.getElementById("mpesaPhone")?.value || "";
          const data = await postJson(window.MYDUKA.mpesaInitiateUrl, {
            items,
            phone,
            ...disc,
          });
          statusEl.classList.remove("d-none");
          statusEl.textContent = data.message || "Waiting for customer PIN...";
          await pollMpesa(data.payment_id);
        } else {
          const totals = computeTotals();
          const data = await postJson(window.MYDUKA.checkoutUrl, {
            items,
            payment_method: "mpesa",
            amount_paid: String(totals.total),
            ...disc,
          });
          showSaleResult(data.sale);
        }
      } else {
        const data = await postJson(window.MYDUKA.checkoutUrl, {
          items,
          payment_method,
          amount_paid: amountPaidInput.value || "0",
          ...disc,
        });
        showSaleResult(data.sale);
      }
    } catch (err) {
      errorBox.textContent = err.message;
      errorBox.classList.remove("d-none");
    } finally {
      completeSaleBtn.disabled = false;
      completeSaleBtn.textContent = "Complete Sale";
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  wireUsbScannerInput();
  wireManualProductAdd();
  wireCartEvents();
  wireCameraScanner();
  wirePaymentMethodUi();
  wireCheckout();
  renderCart();
});
