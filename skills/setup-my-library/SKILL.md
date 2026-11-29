---
name: setup-my-library
description: 新用户 fork（或用模板创建）personal-librarian 仓库后，一键把原作者的读书数据替换为自己的：清空原有笔记、心得、画像、知识树和书单，从微信读书批量导入自己所有书的划线与想法和封面，改好网站署名与链接，并可接着生成阅读画像、知识树和第一期书单。当用户说"把仓库换成我的读书数据、初始化我的图书馆、fork 后导入我的微信读书笔记"时使用。只在 fork 中运行，不会改动上游仓库。
license: PolyForm-Noncommercial-1.0.0 (noncommercial use only; see LICENSE and NOTICE.md in https://github.com/cedar-ai-project/personal-librarian)
---

# 初始化我的图书馆

在用户 fork 的 personal-librarian 仓库根目录下工作，把原作者的读书数据换成用户自己的。两个脚本都在本 skill 的 `scripts/` 目录：

| 脚本 | 作用 |
| ---- | ---- |
| `reset_library.py` | 检查当前不是上游仓库；删除 `notes/`、`reflections/`、`profile/`、`knowledge/`、`recommendations/`；写入 `library.config.json`（网站页脚署名）；把 `LICENSE-CONTENT`、`NOTICE.md` 中原创内容的版权人改为用户；把 README 中的网站链接改为 fork 的 GitHub Pages 地址 |
| `import_weread.py` | 从微信读书拉取所有有笔记的书，每本写入 `notes/<书名>/划线与想法.md`、`cover.jpg`，已读完的书写 `meta.json`，最后运行 `clean_notes.py` 清理 |

## 工作流程

### 第一步：检查环境

1. 确认在仓库根目录（有 `site/`、`skills/`），并且 `git remote get-url origin` 指向用户自己的 fork，而不是 `cedar-ai-project/personal-librarian`。指向上游时停止，告诉用户先在 GitHub 上 fork（或点 **Use this template** 创建仓库）并克隆自己的仓库。
2. 确认工作区干净（`git status`）。
3. 确认已设置 `WEREAD_API_KEY`，未设置时提示 `export WEREAD_API_KEY=<你的apikey>`（在微信读书获取 API Key）。
4. 确认已安装 weread-skills（`npx skills add Tencent/WeChatReading -g`）和本项目的其他 skill（`npx skills add cedar-ai-project/personal-librarian -g`），后续生成画像、知识树、书单时会用到。

### 第二步：询问用户信息

向用户确认：

- **署名**：显示在网站页脚和原创内容版权声明中的名字（可以是昵称）。
- **GitHub 用户名**（可选）：页脚署名会链接到其 GitHub 主页。

### 第三步：预览并清空原有数据

先运行预览，把要删除和修改的内容告诉用户，**得到用户确认后**再正式运行：

```bash
python3 <本 skill 目录>/scripts/reset_library.py --owner "<署名>" --github <用户名> --dry-run
python3 <本 skill 目录>/scripts/reset_library.py --owner "<署名>" --github <用户名>
```

脚本拒绝在上游仓库或有未提交改动时运行，遇到这些提示不要绕过。`LICENSE` 中的 `Required Notice` 是本项目代码的版权声明，PolyForm Noncommercial 许可要求保留，不要修改或删除。

### 第四步：导入微信读书笔记

先列出将要导入的书，告诉用户数量，然后导入：

```bash
python3 <本 skill 目录>/scripts/import_weread.py --list
python3 <本 skill 目录>/scripts/import_weread.py
```

- 脚本按章节整理划线，每条想法紧跟在对应划线后面（`> **想法**：…`），整本书评放在文末「书评」一节，格式与 `write-reading-reflection` 的「划线与想法标准格式」一致。
- 已存在的书默认跳过；用户想重新导出时加 `--overwrite`。
- 有书导入失败时，把失败的书告诉用户，可以单独用 weread-skills 按 AGENTS.md 的约定补导出。
- 导入后运行 `cd site && npm run data`，确认书的数量正确，并抽查一两本书的 `划线与想法.md`。

### 第五步：生成画像、知识树和书单（可选）

询问用户要不要接着生成以下内容，用户同意哪项就调用哪个 skill，按该 skill 的流程与用户确认：

1. `generate-reading-profile`：刷新阅读统计并撰写阅读画像。
2. `build-knowledge-tree`：把导入的书归入知识领域，生成知识树。
3. `recommend-books`：根据画像出第一期书单。

读书心得需要用户口述感悟，不在这里批量生成；告诉用户以后想写哪本书的心得时，调用 `write-reading-reflection` 即可。

### 第六步：上线网站并收尾

1. 再次运行 `cd site && npm run data`，确保没有 `knowledge:` 警告。
2. 提示用户在 GitHub 仓库中完成两项设置（fork 默认不开启）：
   - **Actions** 页面：点击启用 workflows。
   - **Settings → Pages**：Source 选择 **GitHub Actions**。
3. 用 `git status` 列出改动，由用户决定是否提交并推送；推送到 `main` 后网站会自动部署到 README 中的新地址。
4. 提醒用户：仓库代码使用 PolyForm Noncommercial 许可，只能非商业使用；用户自己的笔记、心得等原创内容版权归用户本人。

## 注意事项

- 只删除上面列出的数据目录，不改动 `site/`、`skills/` 的代码，也不改动 `LICENSE`。
- 不要修改各 skill 生成内容末尾指向上游仓库的生成声明链接。
- 不要替用户提交或推送，除非用户明确要求。
