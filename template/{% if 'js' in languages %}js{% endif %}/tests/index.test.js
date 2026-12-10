import { test } from "node:test";
import assert from "node:assert/strict";
import { hello } from "../src/index.js";

test("hello matches the Python", () => assert.equal(hello("world"), "hello, world"));
