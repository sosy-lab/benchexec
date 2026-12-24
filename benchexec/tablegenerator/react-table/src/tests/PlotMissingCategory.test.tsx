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
import { hasNoExpectedVerdictCategories } from "../utils/plot";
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

describe("hasNoExpectedVerdictCategories", () => {
  it("returns true only when at least one result exists and none are correct, wrong, or unknown", () => {
    expect(hasNoExpectedVerdictCategories([])).toBe(false);
    expect(
      hasNoExpectedVerdictCategories(makeTable(["missing", "missing"])),
    ).toBe(true);
    expect(
      hasNoExpectedVerdictCategories(makeTable(["missing", "error", ""])),
    ).toBe(true);
    expect(
      hasNoExpectedVerdictCategories(makeTable(["missing", "correct"])),
    ).toBe(false);
    expect(hasNoExpectedVerdictCategories(makeTable(["wrong"]))).toBe(false);
    expect(hasNoExpectedVerdictCategories(makeTable(["unknown"]))).toBe(false);
  });
});

describe("Default Results filter when no expected-verdict categories exist", () => {
  beforeEach(() => {
    const { newUrl } = constructHashURL(window.location.href, {
      results: null,
      plot: null,
      scaling: null,
      selection: null,
    });
    window.history.pushState({}, "Plot Test", newUrl);
  });

  it("defaults QuantilePlot Results to All, disables dropdown, and renders plot data when only missing/error/empty categories exist", () => {
    const nonVerdictTable = makeTable(["missing", "error", ""]);
    const tree = renderer.create(
      <QuantilePlot
        table={nonVerdictTable}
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

    const seriesLines = tree.root.findAll(
      (el) =>
        el.type === "path" &&
        typeof el.props.className === "string" &&
        el.props.className.includes("rv-xy-plot__series--line"),
    );
    expect(seriesLines.length).toBeGreaterThan(0);
  });

  it("keeps QuantilePlot Results enabled and defaulted to Correct only when non-missing categories exist or whole table has verdicts", () => {
    const mixedTable = makeTable(["missing", "correct"]);
    const mixedTree = renderer.create(
      <QuantilePlot
        table={mixedTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const mixedSelect = findSelectByName(mixedTree.toJSON(), "setting-Results");
    expect(mixedSelect).not.toBeNull();
    expect(mixedSelect?.props.value).toBe("Correct only");
    expect(mixedSelect?.props.disabled).toBe(false);

    const filteredMissingTree = renderer.create(
      <QuantilePlot
        table={makeTable(["missing", "error"])}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
        hasNoExpectedVerdictCategories={false}
      />,
    );
    const filteredSelect = findSelectByName(
      filteredMissingTree.toJSON(),
      "setting-Results",
    );
    expect(filteredSelect).not.toBeNull();
    expect(filteredSelect?.props.value).toBe("Correct only");
    expect(filteredSelect?.props.disabled).toBe(false);
  });

  it("defaults ScatterPlot Results to All, disables dropdown, and renders plot marks when only missing/error/empty categories exist", () => {
    const nonVerdictTable = makeTable(["missing", "error", ""]);
    const tree = renderer.create(
      <ScatterPlot
        table={nonVerdictTable}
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

    const marks = tree.root.findAllByType("circle");
    expect(marks.length).toBeGreaterThan(0);
  });

  it("keeps ScatterPlot Results enabled and defaulted to Correct only when non-missing categories exist or whole table has verdicts", () => {
    const mixedTable = makeTable(["missing", "correct"]);
    const mixedTree = renderer.create(
      <ScatterPlot
        table={mixedTable}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
      />,
    );
    const mixedSelect = findSelectByName(mixedTree.toJSON(), "setting-Results");
    expect(mixedSelect).not.toBeNull();
    expect(mixedSelect?.props.value).toBe("Correct only");
    expect(mixedSelect?.props.disabled).toBe(false);

    const filteredMissingTree = renderer.create(
      <ScatterPlot
        table={makeTable(["missing", "error"])}
        tools={TOOLS}
        columns={COLUMNS}
        hiddenCols={[[]]}
        getRowName={(row: TestRow) => row.id}
        isFullscreen={false}
        hasNoExpectedVerdictCategories={false}
      />,
    );
    const filteredSelect = findSelectByName(
      filteredMissingTree.toJSON(),
      "setting-Results",
    );
    expect(filteredSelect).not.toBeNull();
    expect(filteredSelect?.props.value).toBe("Correct only");
    expect(filteredSelect?.props.disabled).toBe(false);
  });
});
