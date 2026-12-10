import html
import json
import os
from html.parser import HTMLParser

INPUT_HTML = "bookmarks1.html"
OUTPUT_HTML = "bookmarks2.html"


class _BookmarkParser(HTMLParser):
    """넷스케이프 북마크 형식(<DL><p>, 닫히지 않은 <DT>)을 태그 이벤트로 파싱.
    BeautifulSoup 트리 구조에 의존하지 않으므로 <p>/<DT> 중첩 문제가 없음."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.folders = []
        self.stack = []            # 열린 DL마다 대응 폴더(없으면 None)
        self.pending_folder = None  # H3 직후, 다음 DL에 연결될 폴더
        self.in_h3 = False
        self.h3_text = []
        self.in_a = False
        self.a_text = []
        self.a_href = None

    def _path(self):
        return [f["title"] for f in self.stack if f is not None]

    def _current(self):
        for f in reversed(self.stack):
            if f is not None:
                return f
        # 최상위 직속 링크는 '기타 북마크' 폴더로 묶음
        for f in self.folders:
            if f["id"] == "root_misc":
                return f
        misc = {"id": "root_misc", "title": "기타 북마크",
                "full_path": "기타 북마크", "items": []}
        self.folders.insert(0, misc)
        return misc

    def handle_starttag(self, tag, attrs):
        if tag == "dl":
            self.stack.append(self.pending_folder)
            self.pending_folder = None
        elif tag == "h3":
            self.in_h3, self.h3_text = True, []
        elif tag == "a":
            self.in_a, self.a_text = True, []
            self.a_href = dict(attrs).get("href")

    def handle_endtag(self, tag):
        if tag == "dl":
            if self.stack:
                self.stack.pop()
        elif tag == "h3" and self.in_h3:
            self.in_h3 = False
            title = "".join(self.h3_text).strip() or "Untitled"
            folder = {
                "id": f"folder_{len(self.folders)}",
                "title": title,
                "full_path": " / ".join(self._path() + [title]),
                "items": [],
            }
            self.folders.append(folder)
            self.pending_folder = folder
        elif tag == "a" and self.in_a:
            self.in_a = False
            if self.a_href:
                title = "".join(self.a_text).strip() or self.a_href
                self._current()["items"].append({"title": title, "url": self.a_href})

    def handle_data(self, data):
        if self.in_h3:
            self.h3_text.append(data)
        elif self.in_a:
            self.a_text.append(data)


def parse_bookmarks(text):
    p = _BookmarkParser()
    p.feed(text)
    p.close()
    # 항목이 0개인 빈 폴더는 제외
    return [f for f in p.folders if len(f["items"]) > 0]


def build_viewer_html(folders):
    data_json = json.dumps(folders, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Bookmarks Viewer</title>
  <style>
    :root {{
      --bg: #f6f8fa;
      --sidebar-bg: #ffffff;
      --card-bg: #ffffff;
      --text: #1f2328;
      --muted: #656d76;
      --border: #d0d7de;
      --accent: #0969da;
      --accent-soft: #ddf4ff;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans KR", sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      min-height: 100vh;
    }}
    aside {{
      width: 290px;
      min-width: 290px;
      background: var(--sidebar-bg);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      position: sticky;
      top: 0;
      height: 100vh;
    }}
    .sidebar-header {{
      padding: 16px;
      border-bottom: 1px solid var(--border);
    }}
    .sidebar-header h1 {{
      margin: 0 0 10px 0;
      font-size: 18px;
    }}
    .search-input {{
      width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 14px;
      outline: none;
    }}
    .search-input:focus {{
      border-color: var(--accent);
    }}
    .folder-list {{
      overflow-y: auto;
      padding: 8px;
      flex: 1;
    }}
    .folder-btn {{
      width: 100%;
      text-align: left;
      background: transparent;
      border: none;
      border-radius: 6px;
      padding: 8px 10px;
      margin-bottom: 2px;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13.5px;
      color: var(--text);
    }}
    .folder-btn:hover {{
      background: #f3f4f6;
    }}
    .folder-btn.active {{
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 600;
    }}
    .badge {{
      background: #eaeef2;
      color: var(--muted);
      border-radius: 999px;
      padding: 1px 7px;
      font-size: 11.5px;
    }}
    main {{
      flex: 1;
      padding: 24px 28px;
      max-width: 1280px;
    }}
    .main-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      margin-bottom: 18px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 12px;
    }}
    .main-title {{
      margin: 0;
      font-size: 20px;
    }}
    .header-right {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .home-btn {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 6px 12px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: var(--card-bg);
      color: var(--text);
      font-size: 13px;
      text-decoration: none;
      white-space: nowrap;
    }}
    .home-btn:hover {{
      border-color: var(--accent);
      color: var(--accent);
    }}
    .count-text {{
      color: var(--muted);
      font-size: 13px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
      gap: 12px;
    }}
    .card {{
      display: block;
      text-decoration: none;
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 14px;
      color: var(--text);
      transition: transform 0.12s ease, border-color 0.12s ease;
    }}
    .card:hover {{
      transform: translateY(-1px);
      border-color: var(--accent);
    }}
    .card-title {{
      font-size: 14px;
      font-weight: 600;
      line-height: 1.4;
      margin-bottom: 6px;
      word-break: break-word;
    }}
    .card-url {{
      font-size: 12px;
      color: var(--muted);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .card-folder {{
      margin-top: 6px;
      font-size: 11px;
      color: var(--accent);
    }}
    @media (max-width: 768px) {{
      body {{ flex-direction: column; }}
      aside {{ width: 100%; min-width: 0; height: auto; max-height: 260px; position: static; }}
      main {{ padding: 16px; }}
    }}
  </style>
</head>
<body>
  <aside>
    <div class="sidebar-header">
      <h1>Bookmarks</h1>
      <input id="searchBox" class="search-input" type="text" placeholder="제목 또는 URL 검색..." />
    </div>
    <div id="folderList" class="folder-list"></div>
  </aside>
  <main>
    <div class="main-header">
      <h2 id="currentTitle" class="main-title">전체 북마크</h2>
      <div class="header-right">
        <span id="itemCount" class="count-text"></span>
        <a class="home-btn" href="index.html">&larr; 홈으로</a>
      </div>
    </div>
    <div id="cardsGrid" class="grid"></div>
  </main>

  <script>
    const FOLDERS = {data_json};
    let selectedFolderId = "__ALL__";

    const folderListEl = document.getElementById("folderList");
    const cardsGridEl = document.getElementById("cardsGrid");
    const searchBoxEl = document.getElementById("searchBox");
    const currentTitleEl = document.getElementById("currentTitle");
    const itemCountEl = document.getElementById("itemCount");

    function getAllItems() {{
      const all = [];
      for (const f of FOLDERS) {{
        for (const item of f.items) {{
          all.push({{ ...item, folderName: f.full_path }});
        }}
      }}
      return all;
    }}

    function renderFolders() {{
      const totalCount = getAllItems().length;
      folderListEl.innerHTML = "";

      const allBtn = document.createElement("button");
      allBtn.className = "folder-btn" + (selectedFolderId === "__ALL__" ? " active" : "");
      allBtn.innerHTML = `<span>전체 보기</span><span class="badge">${{totalCount}}</span>`;
      allBtn.onclick = () => {{
        selectedFolderId = "__ALL__";
        renderFolders();
        renderCards();
      }};
      folderListEl.appendChild(allBtn);

      for (const f of FOLDERS) {{
        const btn = document.createElement("button");
        btn.className = "folder-btn" + (selectedFolderId === f.id ? " active" : "");
        btn.innerHTML = `<span>${{escapeHtml(f.title)}}</span><span class="badge">${{f.items.length}}</span>`;
        btn.title = f.full_path;
        btn.onclick = () => {{
          selectedFolderId = f.id;
          renderFolders();
          renderCards();
        }};
        folderListEl.appendChild(btn);
      }}
    }}

    function renderCards() {{
      const q = searchBoxEl.value.trim().toLowerCase();
      let items = [];
      let titleText = "전체 북마크";

      if (selectedFolderId === "__ALL__") {{
        items = getAllItems();
      }} else {{
        const found = FOLDERS.find(f => f.id === selectedFolderId);
        if (found) {{
          titleText = found.full_path;
          items = found.items.map(it => ({{ ...it, folderName: found.full_path }}));
        }}
      }}

      if (q) {{
        items = items.filter(it =>
          (it.title && it.title.toLowerCase().includes(q)) ||
          (it.url && it.url.toLowerCase().includes(q)) ||
          (it.folderName && it.folderName.toLowerCase().includes(q))
        );
      }}

      currentTitleEl.textContent = q ? `"${{searchBoxEl.value.trim()}}" 검색 결과` : titleText;
      itemCountEl.textContent = `${{items.length}}개 링크`;
      cardsGridEl.innerHTML = "";

      for (const it of items) {{
        const a = document.createElement("a");
        a.className = "card";
        a.href = it.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.innerHTML = `
          <div class="card-title">${{escapeHtml(it.title)}}</div>
          <div class="card-url">${{escapeHtml(it.url)}}</div>
          <div class="card-folder">${{escapeHtml(it.folderName)}}</div>
        `;
        cardsGridEl.appendChild(a);
      }}
    }}

    function escapeHtml(str) {{
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    searchBoxEl.addEventListener("input", renderCards);
    renderFolders();
    renderCards();
  </script>
</body>
</html>
"""


def main():
    if not os.path.exists(INPUT_HTML):
        raise FileNotFoundError(f"{INPUT_HTML} 파일을 찾을 수 없습니다.")
    with open(INPUT_HTML, "r", encoding="utf-8", errors="replace") as f:
        folders = parse_bookmarks(f.read())
    out_html = build_viewer_html(folders)
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(out_html)
    total = sum(len(f["items"]) for f in folders)
    print(f"완료: {OUTPUT_HTML} 생성됨 (폴더 {len(folders)}개, 링크 {total}개)")


if __name__ == "__main__":
    main()