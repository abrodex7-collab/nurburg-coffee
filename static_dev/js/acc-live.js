const resultPanel = document.querySelector("[data-acc-results]");

if (resultPanel) {
    async function refreshResults() {
        try {
            const response = await fetch(resultPanel.dataset.accResults, { cache: "no-store" });
            if (response.ok && !response.redirected) {
                const html = await response.text();
                if (resultPanel.innerHTML.trim() !== html.trim()) {
                    const openIds = new Set(Array.from(resultPanel.querySelectorAll("details[open][id]"), item => item.id));
                    resultPanel.innerHTML = html;
                    for (const item of resultPanel.querySelectorAll("details[id]")) {
                        item.open = openIds.has(item.id);
                    }
                }
            }
        } catch {
            // Keep the last successfully displayed standings.
        } finally {
            window.setTimeout(refreshResults, 3000);
        }
    }
    window.setTimeout(refreshResults, 3000);
}
