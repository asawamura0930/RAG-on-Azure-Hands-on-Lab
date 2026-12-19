const membersContainer = document.querySelector("#family-members");
const memberTemplate = document.querySelector("#member-template");
const form = document.querySelector("#meal-form");
const submitButton = document.querySelector("#submit-button");
const results = document.querySelector("#results");

function refreshMemberLabels() {
  const memberCards = membersContainer.querySelectorAll(".member-card");
  memberCards.forEach((card, index) => {
    card.querySelector(".member-index").textContent = index + 1;
    card.querySelector(".remove-member").hidden = memberCards.length === 1;
  });
}

function addMember() {
  const card = memberTemplate.content.firstElementChild.cloneNode(true);
  card.querySelector(".remove-member").addEventListener("click", () => {
    card.remove();
    refreshMemberLabels();
  });
  membersContainer.append(card);
  refreshMemberLabels();
}

document.querySelector("#add-member").addEventListener("click", () => {
  if (membersContainer.children.length >= 12) {
    return;
  }
  addMember();
});

function getRequestData() {
  const members = [...membersContainer.querySelectorAll(".member-card")].map((card) => ({
    name: card.querySelector(".member-name").value.trim(),
    age: card.querySelector(".member-age").value.trim(),
    health_notes: card.querySelector(".member-health").value.trim(),
  }));
  const formData = new FormData(form);
  return {
    family_members: members,
    allergies: formData.get("allergies").trim(),
    avoid_foods: formData.get("avoid_foods").trim(),
    preferences: formData.get("preferences").trim(),
    budget: formData.get("budget").trim(),
    cooking_time: formData.get("cooking_time").trim(),
  };
}

function addText(parent, tag, className, value) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = value || "指定なし";
  parent.append(element);
  return element;
}

function renderMealPlan(plan) {
  results.replaceChildren();
  addText(results, "h2", "result-heading", "今週の献立ができました！");
  addText(results, "p", "result-copy", "家族の希望をもとにした7日分のメニューです。");
  const grid = document.createElement("div");
  grid.className = "day-grid";
  plan.days.forEach((day, index) => {
    const card = document.createElement("article");
    card.className = "day-card";
    const heading = document.createElement("h3");
    heading.className = "day-title";
    const dayNumber = document.createElement("span");
    dayNumber.textContent = String(index + 1).padStart(2, "0");
    heading.append(dayNumber, document.createTextNode(day.day || `第${index + 1}日`));
    card.append(heading);

    for (const [label, key] of [["朝", "breakfast"], ["昼", "lunch"], ["晩", "dinner"]]) {
      const row = document.createElement("div");
      row.className = "meal-row";
      addText(row, "span", "meal-label", label);
      addText(row, "span", "meal-name", day[key]);
      card.append(row);
    }

    if (day.note) {
      addText(card, "p", "day-note", day.note);
    }
    grid.append(card);
  });
  results.append(grid);
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  results.replaceChildren();
  results.setAttribute("aria-busy", "true");
  addText(results, "p", "loading-message", "家族にぴったりの献立を考えています…");
  submitButton.disabled = true;
  submitButton.querySelector("span").textContent = "献立を作成中…";

  try {
    const response = await fetch("/meal-plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(getRequestData()),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "献立を作成できませんでした。");
    }
    renderMealPlan(data);
  } catch (error) {
    results.replaceChildren();
    addText(results, "p", "error-message", error.message || "通信に失敗しました。");
  } finally {
    results.setAttribute("aria-busy", "false");
    submitButton.disabled = false;
    submitButton.querySelector("span").textContent = "1週間の献立をつくる";
  }
});

addMember();
