const S = (() => {
    const DAYS = [
        "Дүйсенбі", "Сейсенбі", "Сәрсенбі",
        "Бейсенбі", "Жұма", "Сенбі", "Жексенбі"
    ];

    let cache = [];

    const tok = () => sessionStorage.getItem("tok") || "";
    const role = () => sessionStorage.getItem("role") || "";

    const api = async (p, o = {}) => {
        const h = {"Content-Type": "application/json"};

        if (tok()) {
            h.Authorization = "Bearer " + tok();
        }

        const r = await fetch("/api" + p, {
            ...o,
            headers: {...h, ...(o.headers || {})}
        });

        if (!r.ok) {
            let d = "";
            try {
                d = (await r.json()).detail;
            } catch (e) {}

            throw new Error(d || "Қате: " + r.status);
        }

        return r.status === 204 ? null : r.json();
    };

    const reload = () => api("/lessons").then(d => {
        cache = d;
        return d;
    });

    const ready = reload().catch(() => {
        cache = [];
    });

    const logout = () => {
        sessionStorage.clear();
        location.href = "login.html";
    };

    const shell = (t, s) => {
        const cur = location.pathname.split("/").pop() || "index.html";

        if (!tok() && cur !== "login.html") {
            location.href = "login.html";
            return;
        }

        if (cur === "students.html" && role() !== "admin") {
            location.href = "index.html";
            return;
        }

        const P = [
            ["index.html", "Басты бет"],
            ["kestesi.html", "Сабақ кестесі"],
            ["bugin.html", "Бүгін"],
            ["toptar.html", "Топтар"],
            ["oqytushylar.html", "Оқытушылар"],
            ["biz.html", "Біз туралы"]
        ];
       console.log("ROLE:", role());
       console.log("TOKEN:", tok());
        if (role() === "admin") {
            P.push(["students.html", "Студенттер"]);
        }

        const links = P.map(([h, n]) =>
            `<a href="${h}"${h === cur ? ' aria-current="page"' : ""}>${n}</a>`
        ).join("");

        document.body.insertAdjacentHTML("afterbegin", `
            <header>
                <h1>${t}</h1>
                <p>${s}</p>
            </header>
            <nav>
                ${links}
                <a href="#" id="out">Шығу</a>
            </nav>
        `);

        document.getElementById("out").onclick = e => {
            e.preventDefault();
            logout();
        };
    };

    const toMin = t => {
        const [h, m] = t.split(":").map(Number);
        return h * 60 + m;
    };

    const esc = s => String(s).replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));

    const hours = l => l.reduce(
        (s, i) => s + (toMin(i.end) - toMin(i.start)) / 60,
        0
    );

    const group = (l, k) => {
        const m = {};

        l.forEach(i => {
            const v = i[k] || "—";
            (m[v] = m[v] || []).push(i);
        });

        return Object.entries(m).sort(
            (a, b) => a[0].localeCompare(b[0])
        );
    };

    return {
        DAYS,
        get: () => cache,
        toMin,
        esc,
        hours,
        shell,
        group,
        api,
        reload,
        ready,
        logout,
        isAdmin: () => role() === "admin"
    };
})();
