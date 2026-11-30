// Standards-based JSON Schema validation for the official Databricks CLI schema.
const fs = require("node:fs");
const path = require("node:path");
const [schemaPath, instancePath, modules] = process.argv.slice(2);
const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8"));
const instance = JSON.parse(fs.readFileSync(instancePath, "utf8"));
const dialect = (schema.$schema || "").includes("2019") ? "ajv/dist/2019" :
    (schema.$schema || "").includes("draft-07") ? "ajv" : "ajv/dist/2020";
const Ajv = require(path.join(modules, dialect));
const ajv = new Ajv({strict: false, allErrors: true});
require(path.join(modules, "ajv-formats"))(ajv);
const validate = ajv.compile(schema);
if (!validate(instance)) {
    console.error(JSON.stringify(validate.errors, null, 2));
    process.exit(1);
}
console.log("Official Databricks bundle JSON Schema passed (AJV / ECMAScript regex).");
