import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
    DEPOSIT, INCOME, bandOf, budgetFor, buildCouncils, countryOf, fromLink, homeTypeOf, incomeNeeded, latestPay, money, monthLabel,
    monthlyRepayment, summarise, verdict,
} from '../src/afford/logic.js';

const priceRow = (code, name, all, extra = {}) => ({
    local_authority_code: code, area_name: name, average_price: all, first_time_buyer_price: all * 0.8, flat_price: all * 0.6,
    terraced_price: all * 0.8, semi_detached_price: all, detached_price: all * 1.5, ...extra,
});
const prices = [
    priceRow('E09000020', 'Kensington and Chelsea', 1200000),
    priceRow('S12000018', 'Inverclyde', 120000),
    priceRow('E06000010', 'Hull', 135000),
    priceRow('N09000001', 'Antrim and Newtownabbey', 190000, { flat_price: null, first_time_buyer_price: null }),
];
const pay = [
    { local_authority_code: 'S12000018', period_start_year: '2025-01-01', median_annual_pay_gbp: 30000, is_provisional: false },
    { local_authority_code: 'S12000018', period_start_year: '2026-01-01', median_annual_pay_gbp: 31000, is_provisional: true },
    { local_authority_code: 'E06000010', period_start_year: '2026-01-01', median_annual_pay_gbp: null, is_provisional: true },
    { local_authority_code: 'E06000010', period_start_year: '2025-01-01', median_annual_pay_gbp: '27000', is_provisional: false },
];

test('the budget is four and a half times income plus the deposit', () => {
    assert.equal(budgetFor(40000, 30000), 210000);
    assert.equal(incomeNeeded(210000, 30000), 40000);
    assert.equal(incomeNeeded(20000, 30000), 0, 'a deposit bigger than the price needs no income');
});

test('a mortgage repayment matches the standard annuity sum', () => {
    // £180,000 at 5% over 25 years is £1,052.26 a month.
    assert.equal(Math.round(monthlyRepayment(180000, 5) * 100) / 100, 1052.26);
    assert.equal(monthlyRepayment(0, 5), 0);
    assert.equal(monthlyRepayment(120000, 0), 400);
});

test('values from the link are kept in range and on the step, or fall back', () => {
    assert.equal(fromLink('55500', INCOME), 56000);
    assert.equal(fromLink(5, INCOME), INCOME.min);
    assert.equal(fromLink('lots', DEPOSIT), DEPOSIT.initial);
    assert.equal(fromLink(null, DEPOSIT), DEPOSIT.initial);
    assert.equal(homeTypeOf('nonsense').key, 'all');
    assert.equal(homeTypeOf('flat').field, 'flat_price');
});

test('each council keeps its newest published pay', () => {
    const latest = latestPay(pay);
    assert.deepEqual(latest.get('S12000018'), { value: 31000, year: '2026', provisional: true });
    assert.deepEqual(latest.get('E06000010'), { value: 27000, year: '2025', provisional: false }, 'an empty newer year is skipped');
});

test('councils are counted in and out of reach for the chosen home', () => {
    const councils = buildCouncils(prices, pay);
    assert.equal(councils.get('N09000001').country, 'Northern Ireland');
    const s = summarise(councils, 'all', 150000);
    assert.equal(s.priced, 4);
    assert.equal(s.within, 2);
    assert.equal(s.dearestInReach.name, 'Hull');
    assert.equal(s.cheapestOutOfReach.name, 'Antrim and Newtownabbey');
    const flats = summarise(councils, 'flat', 150000);
    assert.equal(flats.priced, 3);
    assert.equal(flats.missing, 1, 'Northern Ireland has no flat prices');
    assert.equal(flats.byCode.get('N09000001').v.has, false);
});

test('verdicts and colour bands follow the price over the budget', () => {
    const v = verdict(300000, 200000);
    assert.equal(v.ratio, 1.5);
    assert.equal(v.within, false);
    assert.equal(v.gap, 100000);
    assert.equal(bandOf(0.5).label, 'With room to spare');
    assert.equal(bandOf(1).label, 'Just in reach');
    assert.equal(bandOf(1.5).label, 'Up to half as much again');
    assert.equal(bandOf(9).label, 'More than three times');
    assert.equal(verdict(null, 200000).has, false);
});

test('money and months read like a person would say them', () => {
    assert.equal(money(205000), '£205,000');
    assert.equal(money(1171000, { short: true }), '£1.2m');
    assert.equal(money(45200, { short: true }), '£45k');
    assert.equal(monthLabel('2026-09-01'), 'September 2026');
    assert.equal(countryOf('W06000001'), 'Wales');
});

test('the bundled map has one shape for every UK council, coded as the semantic layer codes them', () => {
    const shapes = JSON.parse(readFileSync(new URL('../src/afford/councils.json', import.meta.url)));
    const codes = shapes.features.map((f) => f.properties.code);
    assert.equal(codes.length, 361);
    assert.equal(new Set(codes).size, 361);
    for (const prefix of ['E06', 'E07', 'E08', 'E09', 'W06', 'S12', 'N09']) assert.ok(codes.some((c) => c.startsWith(prefix)), prefix);
});
