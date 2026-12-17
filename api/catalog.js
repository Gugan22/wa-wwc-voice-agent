const { loadJson } = require("./_env");

const WWC_UNIT_CONTACTS = {
  unit_name: "Working with Children (WWC) Screening Unit, Department of Communities (WA)",
  phone: "1800 883 979",
  email: "checkquery@communities.wa.gov.au",
  postal_address: "PO Box 8553, Perth BC, WA 6849",
  hours: "9:30 am to 3:30 pm AWST, Monday to Friday",
  tis_national: "131 450 (Translating and Interpreting Service)",
};

module.exports = function handler(req, res) {
  const catalog = loadJson("web/static/data/catalog.json");
  const q = String((req.query && req.query.q) || "").trim().toLowerCase();
  const section = String((req.query && req.query.section) || "").trim().toLowerCase();

  let items = catalog;
  if (q) {
    items = items.filter(
      (i) =>
        (i.code || "").toLowerCase().includes(q) ||
        (i.title || "").toLowerCase().includes(q) ||
        (i.section || "").toLowerCase().includes(q)
    );
  }
  if (section) {
    items = items.filter((i) => (i.section || "").toLowerCase() === section);
  }

  const sections = [...new Set(catalog.map((c) => c.section))].sort();
  res.status(200).json({
    count: items.length,
    sections,
    contacts: WWC_UNIT_CONTACTS,
    resources: items,
  });
};
