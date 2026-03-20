/*
POS page JavaScript.

NOTE (learning):
- USB barcode scanners act like a keyboard. They typically "type" the barcode digits
  into the focused input and then press Enter.
- Camera scanning uses html5-qrcode (loaded via CDN in the template).
*/

let cart = []; // each item: { productId, barcode, name, unitPrice, qty, subtotal }

function formatMoney(value) {
  return Number(value).toFixed(2);
}

function renderCart() {
  const body = document.getElementById("cartBody");
  const totalEl = document.getElementById("cartTotal");
  const changePreview = document.getElementById("changePreview");

  if (!cart.length) {
    body.innerHTML = `
      <tr>
        <td colspan="5" class="text-muted">No items yet. Scan a barcode to add products.</td>
      </tr>
    `;
    totalEl.textContent = "0.00";
    return;
  }

  let total = 0;
  body.innerHTML = cart
    .map((item, idx) => {
      total += item.subtotal;
      return `
        <tr>
          <td>
            <div class="fw-semibold">${item.name}</div>
            <div class="text-muted small">${item.barcode}</div>
          </td>
          <td class="text-end">KES ${formatMoney(item.unitPrice)}</td>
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
          <td class="text-end">KES ${formatMoney(item.subtotal)}</td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-danger" data-idx="${idx}" data-action="remove">X</button>
          </td>
        </tr>
      `;
    })
    .join("");

  totalEl.textContent = formatMoney(total);
  // Update change preview if amount paid already entered
  if (changePreview) {
    const amountPaidInput = document.getElementById("amountPaid");
    const paid = Number(amountPaidInput?.value || 0);
    changePreview.textContent = formatMoney(Math.max(0, paid - total));
  }
}

function upsertCartItem(product) {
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
      subtotal: 1 * unitPrice,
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
    // For now we use alert. Later we’ll replace with a nicer toast.
    alert(`Barcode ${barcode}: ${err.message}`);
  }
}

function wireUsbScannerInput() {
  const input = document.getElementById("barcodeInput");

  // Start focused for speed, but don't steal focus from other controls.
  input.focus();
  input.addEventListener("blur", () => {
    setTimeout(() => {
      const active = document.activeElement;
      if (!active) return;

      // If user intentionally moved to another interactive control, keep that focus.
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

  // Most scanners send Enter after the barcode.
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
}

function wireCameraScanner() {
  const startBtn = document.getElementById("startCameraScanBtn");
  const stopBtn = document.getElementById("stopCameraScanBtn");
  const targetId = "cameraScanner";

  // html5-qrcode scanner instance
  let scanner = null;

  async function start() {
    if (scanner) return;
    scanner = new Html5Qrcode(targetId);

    startBtn.classList.add("d-none");
    stopBtn.classList.remove("d-none");

    // NOTE (learning):
    // - facingMode: "environment" uses the back camera on phones.
    // - fps and qrbox affect performance and scan quality.
    try {
      await scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 250, height: 250 } },
        async (decodedText) => {
          // When barcode is detected, stop scanning briefly to avoid duplicates.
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

function wireCheckout() {
  const amountPaidInput = document.getElementById("amountPaid");
  const changePreview = document.getElementById("changePreview");
  const paymentMethodSelect = document.getElementById("paymentMethod");
  const completeSaleBtn = document.getElementById("completeSaleBtn");
  const errorBox = document.getElementById("checkoutError");
  const receiptCard = document.getElementById("receiptCard");
  const receiptNumber = document.getElementById("receiptNumber");
  const receiptTotal = document.getElementById("receiptTotal");
  const receiptPaid = document.getElementById("receiptPaid");
  const receiptChange = document.getElementById("receiptChange");
  const receiptMethod = document.getElementById("receiptMethod");

  function recomputeChange() {
    const total = cart.reduce((sum, item) => sum + item.subtotal, 0);
    const paid = Number(amountPaidInput.value || 0);
    changePreview.textContent = formatMoney(Math.max(0, paid - total));
  }

  amountPaidInput.addEventListener("input", recomputeChange);

  completeSaleBtn.addEventListener("click", async () => {
    errorBox.classList.add("d-none");
    errorBox.textContent = "";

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
    const amount_paid = amountPaidInput.value || "0";

    completeSaleBtn.disabled = true;
    completeSaleBtn.textContent = "Processing...";

    try {
      const data = await postJson(window.MYDUKA.checkoutUrl, {
        items,
        payment_method,
        amount_paid,
      });

      const sale = data.sale;
      // Update receipt card
      receiptNumber.textContent = sale.receipt_number;
      receiptTotal.textContent = sale.total_amount;
      receiptPaid.textContent = sale.amount_paid;
      receiptChange.textContent = sale.change_given;
      receiptMethod.textContent = sale.payment_method;
      receiptCard.classList.remove("d-none");

      // Clear cart
      cart = [];
      amountPaidInput.value = "";
      recomputeChange();
      renderCart();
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
  wireCheckout();
  renderCart();
});


