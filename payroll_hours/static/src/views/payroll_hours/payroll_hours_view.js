// Copyright 2026 Avunu LLC (avu.nu)
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import {Component, onWillStart, onWillUpdateProps, useRef, useState} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {browser} from "@web/core/browser/browser";
import {deserializeDateTime} from "@web/core/l10n/dates";
import {localization} from "@web/core/l10n/localization";
import {registry} from "@web/core/registry";
import {KeepLast} from "@web/core/utils/concurrency";
import {useService} from "@web/core/utils/hooks";
import {useSetupAction} from "@web/search/action_hook";
import {Layout} from "@web/search/layout";
import {SearchBar} from "@web/search/search_bar/search_bar";
import {useSearchBarToggler} from "@web/search/search_bar/search_bar_toggler";
import {formatFloatTime} from "@web/views/fields/formatters";
import {listView} from "@web/views/list/list_view";
import {FormViewDialog} from "@web/views/view_dialogs/form_view_dialog";

const STORAGE_KEY = "payroll_hours.tree";

const FLAGS = {
    open: {label: _t("Still clocked in"), className: "text-bg-danger"},
    unclocked: {label: _t("Not clocked"), className: "text-bg-warning"},
    outside: {label: _t("Outside clocked time"), className: "text-bg-warning"},
    running: {label: _t("Running"), className: "text-bg-info"},
    no_times: {label: _t("No times"), className: "text-bg-secondary"},
};

const ICONS = {period: "fa-clock-o", break: "fa-pause-circle-o", lunch: "fa-cutlery"};

function readState() {
    try {
        return JSON.parse(browser.sessionStorage.getItem(STORAGE_KEY)) || {};
    } catch {
        return {};
    }
}

/**
 * The Payroll Hours tree. A view of hr.attendance for its search bar and
 * filters; the rows come whole from `get_payroll_hours`, already totalled.
 */
export class PayrollHoursController extends Component {
    static template = "payroll_hours.PayrollHoursView";
    static components = {Layout, SearchBar};
    static props = {"*": true};

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.keepLast = new KeepLast();
        this.searchBarToggler = useSearchBarToggler();
        useSetupAction({rootRef: useRef("root")});

        // Which rows are open outlives a reload, and a look at the pivot.
        const saved = readState();
        this.state = useState({
            groupBy: saved.groupBy === "day" ? "day" : "employee",
            open: Object.fromEntries((saved.open || []).map((key) => [key, true])),
            data: null,
        });
        this.groupings = [
            {id: "employee", label: _t("By Employee")},
            {id: "day", label: _t("By Day")},
        ];

        onWillStart(() => this.load(this.props));
        onWillUpdateProps(async (nextProps) => {
            if (
                JSON.stringify(nextProps.domain) !== JSON.stringify(this.props.domain)
            ) {
                await this.load(nextProps);
            }
        });
    }

    async load({domain, context} = this.props) {
        this.state.data = await this.keepLast.add(
            this.orm.call("hr.attendance", "get_payroll_hours", [domain], {
                group_by: this.state.groupBy,
                context,
            })
        );
    }

    saveState() {
        const open = Object.keys(this.state.open);
        browser.sessionStorage.setItem(
            STORAGE_KEY,
            JSON.stringify({groupBy: this.state.groupBy, open})
        );
    }

    // ------------------------------------------------------------------
    // Rows
    // ------------------------------------------------------------------

    /** The rows on screen: the tree flattened, closed branches left out. */
    get rows() {
        const rows = [];
        const visit = (row, depth) => {
            const isOpen = Boolean(this.state.open[row.key]);
            rows.push({row, depth, isOpen});
            if (isOpen) {
                row.children.forEach((child) => visit(child, depth + 1));
            }
        };
        this.state.data.rows.forEach((row) => visit(row, 0));
        return rows;
    }

    rowClass({row, depth}) {
        return {
            [`o_payroll_${row.type}`]: true,
            "fw-bold": depth === 0,
            "text-muted": row.type === "break" || row.type === "lunch",
            "text-danger": row.flags.includes("open"),
            o_payroll_clickable: row.children.length > 0 || Boolean(row.res_id),
        };
    }

    /**
     * A row names its own flags. One that only has them from the rows beneath
     * it does so too: closed, it is all there is to see.
     */
    flags(row) {
        return row.flags.map((flag) => ({id: flag, ...FLAGS[flag]}));
    }

    icon(row) {
        return ICONS[row.type];
    }

    times(row) {
        if (!row.start) {
            return "";
        }
        const end = row.end ? this.time(row.end) : _t("now");
        return `${this.time(row.start)} – ${end}`;
    }

    /** Local to the days the server grouped by, whatever zone the browser is in. */
    time(value) {
        return deserializeDateTime(value, {tz: this.state.data.tz}).toFormat(
            localization.shortTimeFormat
        );
    }

    hours(value) {
        return value === false ? "" : formatFloatTime(value, {noLeadingZeroHour: true});
    }

    // ------------------------------------------------------------------
    // Actions
    // ------------------------------------------------------------------

    toggle(row) {
        if (this.state.open[row.key]) {
            delete this.state.open[row.key];
        } else {
            this.state.open[row.key] = true;
        }
        this.saveState();
    }

    expandAll() {
        const visit = (row) => {
            if (row.children.length) {
                this.state.open[row.key] = true;
                row.children.forEach(visit);
            }
        };
        this.state.data.rows.forEach(visit);
        this.saveState();
    }

    collapseAll() {
        this.state.open = {};
        this.saveState();
    }

    async setGroupBy(groupBy) {
        this.state.groupBy = groupBy;
        this.saveState();
        await this.load();
    }

    onRowClick(row) {
        if (row.res_id) {
            this.openRecord(row);
        } else if (row.children.length) {
            this.toggle(row);
        }
    }

    openRecord(row) {
        this.dialog.add(
            FormViewDialog,
            {
                resModel: row.res_model,
                resId: row.res_id,
                viewId: row.view_id,
                title: row.label,
            },
            // However it closes: a button in the form saves without the dialog.
            {onClose: () => this.load()}
        );
    }
}

export const payrollHoursView = {
    ...listView,
    Controller: PayrollHoursController,
    // The tree's own switch groups it.
    searchMenuTypes: ["filter", "favorite"],
};

registry.category("views").add("payroll_hours_tree", payrollHoursView);
