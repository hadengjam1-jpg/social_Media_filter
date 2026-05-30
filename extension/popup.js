const DIMS = [
  { key: "attack",  name: "人身攻击" },
  { key: "region",  name: "地域歧视" },
  { key: "race",    name: "种族歧视" },
  { key: "gender",  name: "性别对立" },
  { key: "sarcasm", name: "阴阳怪气" },
];

const defaults = { attack:true, region:true, race:true, gender:true, sarcasm:false };

async function init() {
  const settings = await chrome.storage.sync.get(defaults);
  const container = document.getElementById("dims");
  DIMS.forEach((d) => {
    const label = document.createElement("label");
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = settings[d.key];
    cb.addEventListener("change", async () => {
      settings[d.key] = cb.checked;
      await chrome.storage.sync.set({ [d.key]: cb.checked });
    });
    label.appendChild(cb);
    label.appendChild(document.createTextNode(d.name));
    container.appendChild(label);
  });
}
init();
