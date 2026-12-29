// FinRAG web page: pick a filing, ask, watch the answer stream in with its sources.
// Model text is never inserted as HTML: it is split into text nodes and citation buttons,
// so nothing the model writes can run as code in the page.
"use strict";

const $ = (id) => document.getElementById(id);
const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g;
const SLOW_MS = 4000; // past this with no token, explain the free-tier rate limit
const EXAMPLES = [
  ["MICROSOFT_2016_10K", "What is the FY2016 COGS for Microsoft?"],
  ["VERIZON_2022_10K", "Is Verizon a capital intensive business based on FY 2022 data?"],
  ["MGMRESORTS_2022_10K", "Has MGM Resorts paid dividends to common shareholders in FY2022?"],
];

let controller = null;

function setStatus(text) {
  $("status").textContent = text;
}

function seconds(ms) {
  return `${(ms / 1000).toFixed(1)} s`;
}

async function loadDocuments() {
  const response = await fetch("/v1/documents");
  if (!response.ok) throw new Error(`could not load filings (${response.status})`);
  const { documents } = await response.json();
  const select = $("doc");
  select.replaceChildren(new Option("Choose a filing…", ""));
  for (const doc of documents) {
    select.add(new Option(`${doc.company}: ${doc.filing}`, doc.doc_name));
  }
  const known = new Set(documents.map((doc) => doc.doc_name));
  for (const [docName, question] of EXAMPLES.filter(([name]) => known.has(name))) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = question.length > 40 ? `${question.slice(0, 38)}…` : question;
    button.title = question;
    button.addEventListener("click", () => {
      select.value = docName;
      $("question").value = question;
    });
    $("examples").append(button);
  }
}

// Text with [n] turned into buttons that jump to source n. Built from text nodes only.
function renderAnswer(text, sourceCount) {
  const parts = [];
  let last = 0;
  for (const match of text.matchAll(CITATION)) {
    parts.push(document.createTextNode(text.slice(last, match.index)));
    for (const n of match[1].split(",").map((s) => Number(s.trim()))) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "cite";
      button.textContent = n;
      if (n >= 1 && n <= sourceCount) {
        button.title = `Show source ${n}`;
        button.addEventListener("click", () => showSource(n));
      } else {
        button.classList.add("invalid");
        button.title = "No such source";
        button.disabled = true;
      }
      parts.push(button);
    }
    last = match.index + match[0].length;
  }
  parts.push(document.createTextNode(text.slice(last)));
  $("answer").replaceChildren(...parts);
}

function showSource(n) {
  const item = $(`source-${n}`);
  if (!item) return;
  item.scrollIntoView({ behavior: "smooth", block: "center" });
  item.classList.add("flash");
  setTimeout(() => item.classList.remove("flash"), 1200);
}

function renderSources(sources) {
  const items = sources.map((source) => {
    const item = document.createElement("li");
    item.id = `source-${source.number}`;
    item.value = source.number;
    const meta = document.createElement("div");
    meta.className = "meta";
    const where = document.createElement("strong");
    where.textContent = `${source.doc_name}, page ${source.page}`;
    meta.append(where, ` · ${source.kind} · score ${source.score}`);
    const snippet = document.createElement("pre");
    snippet.className = "snippet";
    snippet.textContent = source.text;
    item.append(meta, snippet);
    return item;
  });
  $("sources").replaceChildren(...items);
  $("sources-section").hidden = sources.length === 0;
}

const FIGURE_LABELS = {
  cited: (f) => `✓ ${f.text} on cited source ${f.sources.join(", ")}`,
  other_source: (f) => `⚠ ${f.text} only on uncited source ${f.sources.join(", ")}`,
  not_found: (f) => `? ${f.text} not on these pages (may be calculated)`,
};

function renderFigures(figures) {
  const items = figures.map((figure) => {
    const item = document.createElement("li");
    item.className = figure.status;
    item.textContent = FIGURE_LABELS[figure.status](figure);
    return item;
  });
  $("figures").replaceChildren(...items);
}

function finish(done) {
  renderAnswer(done.answer, done.sources.length);
  renderFigures(done.figures);
  for (const citation of done.citations) {
    $(`source-${citation.number}`)?.classList.add("cited");
  }
  const notes = [];
  if (done.refused) notes.push("The model found no answer in the retrieved pages of this filing.");
  if (done.invalid_citations.length) {
    notes.push(`Citations with no matching source: ${done.invalid_citations.join(", ")}.`);
  }
  $("notes").textContent = notes.join(" ");
  const t = done.timings_ms;
  const parts = [
    `retrieval ${seconds(t.retrieval)}`,
    t.rate_limit_wait > 50 ? `rate-limit wait ${seconds(t.rate_limit_wait)}` : null,
    `first token ${seconds(t.first_token)}`,
    `total ${seconds(t.total)}`,
    done.support === null ? null : `figures on cited pages ${Math.round(done.support * 100)}%`,
    done.cached ? "cached" : null,
    `${done.model}, prompt ${done.prompt_version}`,
  ];
  $("timings").textContent = parts.filter(Boolean).join(" · ");
  setStatus("");
}

// Read a text/event-stream body and call onEvent(name, data) for each event.
async function readEvents(response, onEvent) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let end;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let name = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) name = line.slice(7);
        else if (line.startsWith("data: ")) data += line.slice(6);
      }
      onEvent(name, JSON.parse(data));
    }
  }
}

async function errorMessage(response) {
  let detail = "";
  try {
    const body = await response.json();
    detail = typeof body.detail === "string" ? body.detail : body.detail?.message ?? "";
  } catch {
    // not JSON: keep the status line only
  }
  const retry = response.headers.get("retry-after");
  const wait = retry ? ` Try again in about ${retry} s.` : "";
  return `Request failed (${response.status}). ${detail}${wait}`.trim();
}

async function ask(event) {
  event.preventDefault();
  controller?.abort();
  controller = new AbortController();
  const body = { doc_name: $("doc").value, question: $("question").value.trim() };
  let text = "";
  let sourceCount = 0;
  let firstToken = false;

  $("result").hidden = false;
  $("answer").replaceChildren();
  $("figures").replaceChildren();
  $("notes").textContent = "";
  $("timings").textContent = "";
  renderSources([]);
  $("submit").disabled = true;
  $("stop").hidden = false;
  setStatus("Searching the filing…");
  let slow = null;

  try {
    const response = await fetch("/v1/answer/stream", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!response.ok) {
      setStatus(await errorMessage(response));
      return;
    }
    await readEvents(response, (name, data) => {
      if (name === "sources") {
        sourceCount = data.sources.length;
        renderSources(data.sources);
        // After the sources, the time goes to our rate-limit queue and the model's reasoning;
        // it writes the answer itself in well under a second.
        setStatus("Sources found. The model is reading them and reasoning before it writes…");
        slow = setTimeout(() => {
          if (!firstToken) {
            setStatus(
              "Still waiting for the language model: on the free tier it can answer about " +
                "one question a minute.",
            );
          }
        }, SLOW_MS);
      } else if (name === "token") {
        if (!firstToken) setStatus("Writing…");
        firstToken = true;
        text += data.text;
        renderAnswer(text, sourceCount);
      } else if (name === "done") {
        finish(data);
      } else if (name === "error") {
        const retry = data.retry_after_s ? ` Try again in about ${Math.ceil(data.retry_after_s)} s.` : "";
        setStatus(`${data.message}${retry}`);
      }
    });
  } catch (error) {
    setStatus(error.name === "AbortError" ? "Stopped." : `Something went wrong: ${error.message}`);
  } finally {
    clearTimeout(slow);
    $("submit").disabled = false;
    $("stop").hidden = true;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  $("ask").addEventListener("submit", ask);
  $("stop").addEventListener("click", () => controller?.abort());
  loadDocuments().catch((error) => setStatus(error.message));
});
