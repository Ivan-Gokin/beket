"""The pages that show a bulletin: the front page with the newest one, and a page for each issue.

The markup says what a part is, not how it looks: each news item stands in a card of its own, so that a look can put it on a sheet of paper.
site/style.css makes it plain, content/look/ decorates it. A map on the front page appears only if the look has a picture for it, look/map.webp."""
import re

from . import bulletin, girs
from .guide import _, _url

EARLIER = 3             # issues before the newest one, shown with their headlines on the front page


class Front:
    """The part of site.Site that builds these pages."""

    # ---------- the words around an issue ----------

    def headlines(self, day):
        return [title for _need, title, *_rest in bulletin.news(self.bulletins[day][self.lang])] if day in self.bulletins else [heading for heading, intro, _parts in self.briefs[day][self.lang][1] if intro]

    def titled(self, day):
        """(title, period) of an issue: "Weekly bulletin" and "24-31.12.2026"."""
        title, _comma, period = (self.bulletins[day][self.lang].title if day in self.bulletins else self.briefs[day][self.lang][0]).partition(", ")
        return title, period or title

    def period(self, day):
        return self.titled(day)[1]

    def _issue(self, day):
        """The text of a bulletin with links to its parts: {head, parts, toc, news, flaws, key}."""
        paper = self.bulletins[day][self.lang]
        issue = bulletin.render(paper, self.t, self.place("scales"), self.place("tlp"))
        issue["news"] = next((at for at, head, inside in issue["parts"] if any(i.startswith("<h3") for i in inside)), "h1")
        issue["flaws"] = next((at for at, head, inside in issue["parts"] if any("<tr id=" in i for i in inside)), "h1")
        issue["key"] = next((at for at, head, _inside in issue["parts"][1:] if 'class="gir"' not in head), "")          # an older issue explains the marks itself: it is the only section that isn't a requirement
        return issue

    # ---------- the parts of a page ----------

    def desk(self, day, issue=None):
        """The top of the front page: what this is, where to go, the week in numbers and the map."""
        title, period = self.titled(day)
        nb = lambda x: f'<span class="nb">{_(x)}</span>'
        chapters = self.chapters()
        menu = [("scroll main", "#h1", self.t("main-points"))] if issue else []
        menu += [("scroll", "#earlier", self.t("earlier-briefs"))] if len(self.issues) > 1 else []
        menu += [("strap", self.link(chapters[0][0]), self.t("menu-method"))] if chapters else []
        menu += [("strap", self.place("sources"), self.t("base-sources"))] if self.place("sources") else []
        menu = "".join(f'<li><a class="{k}" href="{to}">{t}</a></li>' for k, to, t in menu)
        return f'''<div class="desk"><div class="hello"><h1>{_(title)}</h1><p class="aim">{self.t("front-aim")}</p>
<p class="per"><a href="{self.link("brief-" + day)}">{self.t("issue", period=nb(period))}</a>. {self.t("published-on")} {nb(self.day(day))}{self.changed(day)}. <a href="{self.link("index#about")}">{self.t("who-writes")}</a></p>
{f'<nav aria-label="{self.t("sections")}"><ul class="menu">{menu}</ul></nav>' if menu else ""}</div>
{self.counts(day, issue) + self.map(day, "beside") if issue else ""}</div>
'''

    def changed(self, day):
        """The newest correction beside the date, for those who read the issue before it."""
        fixed = bulletin.fixes(self.bulletins[day][self.lang]) if day in self.bulletins else []
        return f', <a href="#d{fixed[0][0]}">{_(fixed[0][1][:1].lower() + fixed[0][1][1:])}</a>' if fixed else ""

    def counts(self, day, issue):
        """The week in numbers. Each number leads to what it counts."""
        paper = self.bulletins[day][self.lang]
        first = sum(key == "first" for key, _words in bulletin.queue(paper)[0].values())
        numbers = [("news", len(bulletin.news(paper)), "toc"), ("flaws", len(bulletin.flaws(paper)), issue["flaws"]), ("first", first, "h1"), ("exploits", len(bulletin.with_exploit(paper)), "poc")]
        cells = "".join(f'<li class="c-{k}"><a href="#{to}"><b>{n}</b> <span>{self.counted(n, "week-" + k)}</span></a></li>' for k, n, to in numbers if n)
        return f'<section class="counts" aria-label="{self.t("this-week")}"><ul class="w">{cells}</ul></section>\n' if cells else ""

    def map(self, day, where):
        """The news of the week as flags: attacks on this country stand at home, the rest around it. Wide screens show the map beside the title, narrow ones under the main points."""
        pins, spot = bulletin.pins(self.bulletins[day][self.lang]), bulletin.anchors(self.bulletins[day][self.lang])[0]
        if not pins or not (self.look / "map.webp").is_file():
            return ""
        up, flags, seen = "../" if self.lang == "en" else "", "", {}
        for need, name, words, n in pins:
            place = "home" if need == girs.ATTACKS else "away"
            seen[place] = seen.get(place, 0) + 1
            flags += f'<a class="pin {place} at{seen[place]}" href="#{spot[n]}"><u>{_(name)}</u> <small>{_(words)}</small></a>'
        phone = f'<source media="(max-width: 600px)" srcset="{up}look/map-phone.webp">' if (self.look / "map-phone.webp").is_file() else ""
        lazy = "" if where == "beside" else ' loading="lazy"'
        return f'<div class="sheet map {where}"><div class="in"><p class="mt">{self.t("map-title")}</p><picture>{phone}<img{lazy} src="{up}look/map.webp" alt="{self.t("map-alt")}"></picture>{flags}</div></div>\n'

    def legend(self, issue):
        """The marks in one paragraph, where they are first met."""
        said = self.marks()
        words = " ".join(f'<span class="tag {k}">{_(name)}</span> {said[name]}.' for k, by in bulletin.words().names.items() if (name := by[self.lang]) in said)
        rating = f'<a class="adm" href="{self.place("scales")}">[B2]</a>' if self.place("scales") else '<b class="adm">[B2]</b>'
        whole = f'#{issue["key"]}' if issue["key"] else self.place("marks")
        more = f' <a href="{whole}">{self.t("marks-more")}</a>' if whole else ""
        return f'<p class="marks-key"><b>{self.t("marks")}</b> {rating} {self.t("mark-rating-means")} {words} {self.t("mark-gir-means")}{more}</p>\n'

    def marks(self):
        """{mark: what it means} from the table of marks in the book, so that the words stand in one place only."""
        if not self.place("marks"):
            return {}
        section = next(s for s in self.book[self.at["marks"][0]][self.lang].sections if s.id == "marks")
        return {r[0].strip("*"): self.words_of(r[1]).rstrip(".") for kind, *x in section.items if kind == "table" for r in x[1]}

    def opening(self, day, issue, front):
        """The first sheet: the label, the corrections, the main points and the contents."""
        title, period = self.titled(day)
        top = "" if front else f'<div class="w top"><h1>{_(title)} <span class="per">{self.t("issue", period=_(period))}</span></h1><p>{self.t("published-on")} {self.day(day)}. <a href="{self.link("index#about")}">{self.t("who-writes")}</a></p></div>\n'
        _at, head, inside = issue["parts"][0]
        rss = f'<p class="rss"><a class="go" href="feed.xml">{self.t("subscribe")}</a></p>' if front else ""
        return f'''<div class="sheet long sealed"><div class="in">{top}<div class="w paper"><div class="meta">{issue["head"]}</div>
{head}{"".join(inside)}{issue["fixes"]}{self.legend(issue)}<nav id="toc" aria-label="{self.t("contents")}"><b>{self.t("contents")}</b>{issue["toc"]}</nav>{rss}</div></div></div>
'''

    def cards(self, issue):
        """The other sections: a heading, then a card for each news item or for the table."""
        out, up = "", f'<a href="#toc">{self.t("to-contents")}</a>'
        for at, head, inside in issue["parts"][1:]:
            table = at == issue["flaws"]
            back = f'<p class="back">{f"""<a href="#h1">{self.t("to-main-points")}</a> """ if table else ""}{up}</p>'
            wide = " wide" if table else ""
            out += head.replace(f'id="{at}"', f'id="{at}" class="band{wide}"', 1) + "".join(f'<article class="card-sheet{wide}"><div class="paper">{i}{back}</div></article>\n' for i in inside)
        return out

    def _whole(self, day, front=False):
        issue = self._issue(day)
        first = self.desk(day, issue) if front else ""
        return first + self.opening(day, issue, front) + (self.map(day, "below") if front else "") + self.cards(issue) + self.ask(day)

    def lead(self):
        """The newest issue, whole, at the top of the front page, and under it the ones before: the site is read like a feed."""
        if not self.issues:
            return ""
        day = self.issues[-1]
        if day in self.bulletins:
            return self._whole(day, front=True) + self.earlier(day)
        return self.desk(day) + self.sheet(f'<div class="w b">{self.sections(self.briefs[day][self.lang][1])}</div>') + self.ask(day) + self.earlier(day)

    @staticmethod
    def sheet(inside):
        return f'<div class="sheet long"><div class="in">{inside}</div></div>\n'

    def earlier(self, day):
        """The issues before this one with their headlines, and a way to the rest."""
        before = [d for d in reversed(self.issues) if d < day]
        cards = "".join(f'<li><h3><a class="scroll" href="{self.link("brief-" + d)}">{_(self.period(d))}</a></h3>' + "".join(f"<p>{_(x)}</p>" for x in self.headlines(d)) + "</li>" for d in before[:EARLIER])
        rest = "".join(f'<li><a href="{self.link("brief-" + d)}">{_(self.period(d))}</a></li>' for d in before[EARLIER:])
        more = f'<details><summary>{self.t("other-briefs")}</summary><ul>{rest}</ul></details>' if rest else ""
        return f'<section class="earlier" id="earlier"><h2 class="band">{self.t("earlier-briefs")}</h2><ul>{cards}</ul>{more}</section>\n' if cards else ""

    def neighbours(self, day):
        """From an issue to the one after it, the one before it, and the list."""
        k = self.issues.index(day)
        links = [(self.t("issue-after"), "brief-" + self.issues[k + 1], self.period(self.issues[k + 1]))] if k + 1 < len(self.issues) else []
        links += [(self.t("issue-before"), "brief-" + self.issues[k - 1], self.period(self.issues[k - 1]))] if k else []
        links += [(self.t("issue-rest"), "index#earlier", self.t("all-issues"))] if len(self.issues) > 2 else []
        cells = "".join(f'<li><span class="s">{words}</span> <a class="scroll" href="{self.link(to)}">{_(name)}</a></li>' for words, to, name in links)
        return f'<nav class="neighbours" aria-label="{self.t("other-briefs")}"><ul>{cells}</ul></nav>\n' if cells else ""

    def outdated(self, day):
        """A line above an issue that is no longer the newest."""
        return f'<p class="outdated"><b>{self.t("old-issue", period=_(self.period(day)))}</b> <a href="{self.link("index")}">{self.t("newer-issue")}</a></p>\n' if day != self.issues[-1] else ""

    def asking(self, page):
        """The words that ask for an answer, with the form and the way to report an error. Nothing without a form."""
        to = self._goes("feedback") if self.method else None
        wrong = self.report(page)
        wrong = f'<p class="s">{self.t("report-ask")} {wrong}</p>' if wrong else ""
        return f'''<p class="text">{self.t("feedback-ask")}</p>
<a class="go" href="{to[0]}">{to[1]}</a><p class="s">{self.t("feedback-public")}</p>{wrong}''' if to else ""

    def ask(self, day):
        """The invitation to answer, under each issue, and beside it the way to the method."""
        inside = self.asking("brief-" + day)
        book = next((f'<a class="tobook" href="{self.place(x)}"><span>{self.t(words)}</span> <small>{self.t("menu-method")}</small></a>' for x, words in (("marks", "marks-more"), ("scales", "base-scales")) if self.place(x)), "")
        return f'''<div class="last"><section class="card-sheet" id="feedback"><div class="paper"><h2>{self.t("feedback-title")}</h2>{inside}</div></section>{book}</div>
''' if inside else ""

    def spread(self):
        """About the project on the left page, the method on the right one."""
        chapters = self.chapters()
        how = f' <a href="{self.link("book")}">{self.t("how-pipeline")}</a>' if self.place("pipeline") else ""
        name = self.set["means"].get(self.lang)
        left = (f"<p>{_(name)}</p>\n" if name else "") + f"<p>{self.t('front-aim')} {self.t('about-text')}{how}</p>\n" + "".join(f"<p><b>{self.t(f'how-{k}-title')}</b> {self.t(f'how-{k}')}</p>\n" for k in ("rules", "person", "tracking"))
        about = lambda p: _(self.phases[p]["what"][self.lang]).rstrip(".") if p in self.phases else self.t("about-" + p)
        right = "".join(f'<li><a href="{self.link(p)}">{name}<span>{about(p)}</span></a></li>' for p, name in chapters if p != "book")
        right = f'<div class="right"><h2><a href="{self.link(chapters[0][0])}">{self.t("menu-method")}</a></h2><ul class="index">{right}</ul></div>' if right else ""
        return f'<section id="about" class="spread"><div class="left"><h2>{self.t("about")}</h2>{left}</div>{right}</section>\n'

    # ---------- pages ----------

    def bulletin_page(self, day):
        return self.shell("brief-" + day, self.bulletins[day][self.lang].title, self.outdated(day) + self._whole(day) + self.neighbours(day), sheet=False)

    def brief_page(self, day):
        title, sections = self.briefs[day][self.lang]
        return self.shell("brief-" + day, title, self.outdated(day) + self.sheet(self.top(self.t("weekly-brief"), _(self.period(day))) + f'<div class="w b">{self.sections(sections)}</div>') + self.ask(day) + self.neighbours(day), sheet=False)
