// This file is part of BenchExec, a framework for reliable benchmarking:
// https://github.com/sosy-lab/benchexec
//
// SPDX-FileCopyrightText: 2019-2020 Dirk Beyer <https://www.sosy-lab.org>
//
// SPDX-License-Identifier: Apache-2.0

import React from "react";
import * as renderer from "react-test-renderer";
import QuantilePlot from "../components/QuantilePlot.js";
import ScatterPlot from "../components/ScatterPlot.js";
import { hasOnlyMissingCategories } from "../utils/plot";
import { constructHashURL } from "../utils/utils";

type TestRow = {
  id: string;
  results: Array<{
    category: string;
    values: Array<{ raw: string }>;
  }>;
};

const TOOLS = [
  {
    toolIdx: 0,
    tool: "toolA",
    date: "2026-12-01",
    name: "runA",
    columns: [
      { colIdx: 0, display_title: "status", type: "status", unit: "" },
      { colIdx: 1, display_title: "cputime", type: "measure", unit: "s" },
    ],
  },
];

const COLUMNS = [["status", "cputime"]];

function makeTable(categories: string[]): TestRow[] {
  return categories.map((category, i) => ({
    id: `task-${i}`,
    results: [
      {
        category,
        values: [{ raw: "true" }, { raw: String((i + 1) * 1.5) }],
      },
    ],
  }));
}

function findSelectByName(
  node: unknown,
  name: string,
): { props: Record<string, unknown> } | null {
  if (!node || typeof node !== "object") {
    return null;
  }
  const el = node as {
    type?: string;
    props?: Record<string, unknown>;
    children?: unknown[];
  };
  if (el.type === "select" && el.props && el.props.name === name) {
    return { props: el.props };
  }
  const children = Array.isArray(el.children) ? el.children : [];
  for (const child of children) {
    const found = findSelectByName(child, name);
    if (found) {
      return found;
    }
  }
  return null;
}

describe("hasOnlyMissingCategories", () => {
  it("returns true only when all results have category missing", () => {
    expect(hasOnlyMissingCategories([])).toBe(false);
    expect(hasOnlyMissingCategories(makeTable(["missing", "missing"]))).toBe(
      true,
    );
    expect(hasOnlyMissingCategories(makeTable(["missing", "correct"]))).toBe(
      false,
    );
    expect(hasOnlyMissingCategories(makeTable(["wrong"]))).toBe(false);
  });
});

describe("Default Results filter when all categories are missing", () => {
  beforeEach(() => {
    const { newUrl } = constructHashURL(window.location.href, {
      results: null,
      plot: null,
      scaling: null,
      selection: null,
    });
    window.history.pushState({}, "Plot Test", newUrl);
  });

  it("defaults QuantilePlot Results to All and disables dropdown when all categories are missing", () => {
    const missingTable = makeTable(["missing", "missing"]);
    const tree = renderer.create(
      <QuantilePlot
        table={missingTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const instance = tree.getInstance() as unknown as {
      state: { results: string; isResultSelectionDisabled: boolean };
    };
    expect(instance.state.results).toBe("All");
    expect(instance.state.isResultSelectionDisabled).toBe(true);
    const select = findSelectByName(tree.toJSON(), "setting-Results");
    expect(select).not.toBeNull();
    expect(select?.props.disabled).toBe(true);
  });

  it("keeps QuantilePlot Results enabled and defaulted to Correct only when non-missing categories exist", () => {
    const mixedTable = makeTable(["missing", "correct"]);
    const tree = renderer.create(
      <QuantilePlot
        table={mixedTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const select = findSelectByName(tree.toJSON(), "setting-Results");
    expect(select).not.toBeNull();
    expect(select?.props.value).toBe("Correct only");
    expect(select?.props.disabled).toBe(false);
  });

  it("defaults ScatterPlot Results to All and disables dropdown when all categories are missing", () => {
    const missingTable = makeTable(["missing", "missing"]);
    const tree = renderer.create(
      <ScatterPlot
        table={missingTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const instance = tree.getInstance() as unknown as {
      state: { results: string; isResultSelectionDisabled: boolean };
    };
    expect(instance.state.results).toBe("All");
    expect(instance.state.isResultSelectionDisabled).toBe(true);
    const select = findSelectByName(tree.toJSON(), "setting-Results");
    expect(select).not.toBeNull();
    expect(select?.props.disabled).toBe(true);
  });

  it("keeps ScatterPlot Results enabled and defaulted to Correct only when non-missing categories exist", () => {
    const mixedTable = makeTable(["missing", "correct"]);
    const tree = renderer.create(
      <ScatterPlot
        table={mixedTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const select = findSelectByName(tree.toJSON(), "setting-Results");
    expect(select).not.toBeNull();
    expect(select?.props.value).toBe("Correct only");
    expect(select?.props.disabled).toBe(false);
  });
});
