let keywords = [];

async function loadKeywords() {
    const res = await axios.get("/api/sensitive");
    keywords = res.data;
    renderKeywords();
}

function renderKeywords() {
    const container = document.getElementById("sensitive-list");
    container.innerHTML = keywords.map(w =>
        `<span style="display:inline-block;margin:5px;padding:5px 10px;background:#eee;border-radius:5px;">${w}</span>`
    ).join("");
}

function addKeyword() {
    const val = document.getElementById("new-word").value.trim();
    if (val && !keywords.includes(val)) {
        keywords.push(val);
        renderKeywords();
    }
}

async function saveKeywords() {
    await axios.post("/api/sensitive", { keywords });
    alert("敏感字段已保存！");
}

async function runCheck() {
    // const res = await axios.get("https://qy.do1.com.cn/qiqiao2/console/api/v1/bpms-workbench/applications?delete=false&name=&applicationGroupId=&page=&pageSize=&display=true&isList=false&appStatus=&_t=1763001934722", {
    //     headers: {
    //         'x-auth0-token': '89a7f7e429151241d0f79fb6b1498f44'
    //     }
    // });
    const res = await axios.get("/api/check_apps");
    console.log(res.data);
    const tbody = document.querySelector("#result-table tbody");
    tbody.innerHTML = res.data.map(r =>
        `<tr>
      <td>${r.type}</td>
      <td>${r.name}</td>
      <td>${r.sensitive.join(", ") || "无"}</td>
    </tr>`
    ).join("");
}

window.onload = loadKeywords;
