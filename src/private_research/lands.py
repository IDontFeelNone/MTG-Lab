"""Historical observations → conditional operation projections. Never an admission API."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from card_intelligence import mana_window, semantic_closure_policy as closure
from card_intelligence.land_overlay import (
    CARD_NAMESPACE, PRINTING_NAMESPACE, OBSERVATION_NAMESPACE, DESIGN_ID,
)
from card_intelligence.families import reports
from card_intelligence.procedures import population
from card_intelligence.state_mana import model
from card_rules_pilot import contract, land_decision, mana_scenario_policy as scenario
from gameplay_rules.costs import plan_mana_payment

from . import lands_data as data, scope


VERSION = 'private-research-historical-abilities-v1'
_UTILITY = 'targeted_land_tapping_utility'
_TRIGGER = 'damage_trigger_without_mana_output'
_INDEX = 'a2adaec51f64e4c584f80026b820a426fe40b0d75abf353d9d39b82b6952f1e6'
_RELEASE = 'scryfall-mb2-30754638264-1'
_DECISION = 'sha256:648ebea0994f5d400664b35db6fcd5bcbc7feadeb0d28e039ecd55ed0c243075'


def _require(ok, code):
    if not ok:
        raise ValueError(code)


def implementation_identity():
    inventory = reports.dependency_inventory()
    here = Path(__file__).parent
    for name in ('__init__', 'lands', 'lands_data', 'options', 'procedure', 'scope'):
        path = here / (name + '.py')
        _require(path.resolve() == path.absolute() and path.stat().st_size <= 65_536,
                 'IMPLEMENTATION_MISMATCH')
        inventory['private_research/' + path.name] = sha256(path.read_bytes()).hexdigest()
    return contract.identity(VERSION, dict(files=inventory), 'implementation_id')


_IMPORTED = implementation_identity()


def _seal(**fields):
    _require(implementation_identity() == _IMPORTED, 'IMPLEMENTATION_MISMATCH')
    return contract.seal(VERSION, dict(version=VERSION, implementation_id=_IMPORTED,
        scope_check=scope.require('history', 'land-v1', 'observe')['check_id'], **fields), 'id')


def _subjects():
    # The design's two metadata files and the decision reference were checked
    # when authoring the projection. They are never a live overlay admission.
    evidence = scope.require('history', 'land-v1', 'observe')['evidence']
    _require(evidence['decision_id'] == land_decision.DECISION_ID == _DECISION and
             evidence['identity-joins.json']['sha256'] ==
             'fe1a46b234fa5a4e4820348326fa6e8a9ebd73b78f85975d78a1043fb6a09fa8' and
             evidence['source-bindings.json']['sha256'] ==
             '0270b844d874eb88f0b7b5705198140a2d1e5d4762ada4d3f3ed7d8236162de8',
             'HISTORICAL_REFERENCE')
    raw = json.dumps([data.OBSERVATIONS, data.READINGS], separators=(',', ':')).encode()
    _require(sha256(raw).hexdigest() == _INDEX and
             tuple((r.subject, r.candidate) for r in data.READINGS) == land_decision.CANDIDATE_IDS,
             'CANDIDATE_OR_SIBLING_DRIFT')
    return {r.subject: r for r in data.READINGS}


def _get(subject):
    rows = _subjects()
    _require(type(subject) is str and subject in rows, 'UNKNOWN_HISTORICAL_SUBJECT')
    return rows[subject]


def _siblings(row):
    return [r for r in data.READINGS if r.card == row.card and r != row]


def _reference(row):
    item = next(x for x in data.OBSERVATIONS if x.card == row.card)
    return dict(
        subject=row.subject, candidate_id=row.candidate, field_id=row.field,
        card=[CARD_NAMESPACE, item.card], printing=[PRINTING_NAMESPACE, item.printing],
        observation=[OBSERVATION_NAMESPACE, item.observation], face='host_card',
        release=_RELEASE, dossier_id=item.dossier, historical_decision=_DECISION,
        collection=land_decision.COLLECTION_ID, historical_context=land_decision.CONTEXT_ID,
        design_package=DESIGN_ID, mapping_id='sha256:' + _INDEX,
        siblings={r.subject: r.candidate for r in _siblings(row)},
        pattern=row.pattern, generic_cost=None if row.pattern == _TRIGGER else row.price,
        damage_clause=row.exposure, trigger=row.pattern == _TRIGGER,
        tap_cost=row.pattern != _TRIGGER, interpretation='ACCEPTED_BOUNDED_RETAINED_TEXT',
        mapping_review='PENDING', current_oracle='NOT_VERIFIED',
        execution_authority='BLOCKED')


def inventory():
    """Historical references and the remaining gate to an authoritative answer."""
    rows = _subjects()
    # The owner-supplied decision is a historical reference only. In
    # particular, inputs to a new overlay admission are absent here.
    facts = [dict(key='text.accepted', state='ESTABLISHED', level='accepted_interpretation',
                  evidence_refs=['decision'])]
    result = closure.evaluate(closure.requirements(), facts, dict(decision=dict(
        identity=_DECISION, pointer='/decision', scope='Owner report, retained scope only')))
    return _seal(
        subjects=[_reference(r) for r in rows.values()], closure=result,
        historical=dict(decision=_DECISION, reported_owner_acceptance=True,
                        reported_pm_recommendation=True, authenticated_event=None,
                        decision_time=None, freshly_read=False, oracle_checked=False),
        unknowns=['current_oracle', 'applicable_rules_release', 'complete_legality',
                  'real_payment', 'gameplay_execution', 'operator_identity'])


def _assess_window(row, priority):
    if row.pattern in (_TRIGGER, _UTILITY):
        return dict(status='OUTSIDE_ACTIVATED_MANA_WINDOW')
    from . import procedure

    props, ids = procedure._evidence()
    finding = mana_window.evaluate_propositions(props, mana_window.hypothetical_context(
        classification='ACTIVATED_MANA', stack_use='NO', payment_opportunity='ABSENT',
        priority_opportunity={True: 'YES', False: 'NO', None: 'UNKNOWN'}[priority]))
    return dict(finding, dependencies=ids)


def _exposure(row, edge, activated):
    """Separate newly observable triggers from effects owned by one activation."""
    if not edge:
        return []
    return [dict(subject=op.subject, amount=op.exposure,
                 when='PENDING_TRIGGER' if op.pattern == _TRIGGER else 'IN_ACTIVATION')
            for op in [row, *_siblings(row)]
            if op.exposure and (op.pattern == _TRIGGER or (activated and op == row))]


def _potential(row, state, palette, choice):
    pattern = row.pattern
    if pattern == 'commander_color_context_dependent':
        if palette is None:
            return 'MISSING_PALETTE', None
        _require(type(palette) is list and len(palette) <= 5 and
                 all(c in scenario.COLORS for c in palette) and len(set(palette)) == len(palette),
                 'INVALID_PALETTE')
        if not palette:
            _require(choice is None, 'INELIGIBLE_CHOICE')
            return 'EMPTY_PALETTE', None
    colors = list(scenario.COLORS) if pattern == 'unrestricted_color_choice' else palette
    if choice is not None:
        _require(colors and choice in colors, 'INELIGIBLE_CHOICE')
    kind = '$color' if colors else 'C'
    quantity = dict(op='constant', value=1)
    if pattern == 'swamp_count_dependent':
        if state is None:
            return 'MISSING_POPULATION', None
        kind = 'B'
        quantity = dict(op='objects', where=[
            {'field': 'zone', 'is': 'battlefield'},
            {'field': 'controller', 'is': 'A'},
            {'field': 'subtypes', 'is': 'Swamp'}])
    definition = dict(
        version='mechanical-output-v1', policies={}, choices={'color': colors} if colors else {},
        cost=('{' + str(row.price) + '}, ' if row.price else '') + '{T}',
        outputs=[dict(id='out', kind=kind, quantity=quantity)])
    result = population.evaluate(definition, {'objects': []} if state is None else state,
                                 {} if choice is None else dict(color=choice), {})
    return result['status'], result


def analyze(subject, *, stock=None, state=None, palette=None, choice=None,
            priority=True, eligible=None, tapped=False, event=None):
    """Single ability under explicit premises. Stock is unrestricted prior C."""
    row = _get(subject)
    q = json.loads(contract.owned(dict(subject=subject, stock=stock, state=state, palette=palette,
        choice=choice, priority=priority, eligible=eligible, tapped=tapped, event=event),
        limit=model.REQUEST_BYTES))
    _require(all(type(x) is bool or x is None for x in (priority, eligible, tapped)),
             'UNKNOWN_OR_BOOLEAN_REQUIRED')
    _require(stock is None or (type(stock) is int and 0 <= stock <= model.MAX_QUANTITY),
             'STOCK_LIMIT')
    _require((palette is None or row.pattern == 'commander_color_context_dependent') and
             (state is None or row.pattern == 'swamp_count_dependent') and
             (event is None or (row.pattern == _TRIGGER and event in ('tap', 'none'))) and
             (eligible is None or row.pattern == _UTILITY) and
             (choice is None or row.pattern in ('commander_color_context_dependent',
                                                'unrestricted_color_choice')),
             'INCOMPATIBLE_CONTEXT')
    _require(choice is None or choice in scenario.COLORS, 'INVALID_COLOR')
    report = dict(request=q, binding=_reference(row), window=_assess_window(row, priority),
                  scope='CONDITIONAL_ONLY', legal_activation='NOT_ESTABLISHED',
                  pending_or_owned=None, delta_units=None, remaining_units=None)
    if row.pattern == _TRIGGER:
        _require(event != 'tap' or tapped is not True, 'CONTRADICTORY_TAP_EVENT')
        status = 'UNRESOLVED' if event is None else 'OBSERVED_PREMISE'
        if event is not None:
            report.update(pending_or_owned=_exposure(row, event == 'tap', False))
    else:
        if row.pattern == _UTILITY:
            potential = None
            status = 'TARGET_REQUIRED' if eligible is None else 'CONDITIONAL_TARGET'
        else:
            status, potential = _potential(row, q['state'], q['palette'], choice)
        payment = None
        if stock is not None:
            payment = plan_mana_payment(dict(kind='mana', known=True, unsupported=[],
                generic=row.price, colored={}), {'C': stock}, model.KINDS).to_dict()
        report.update(potential=potential, prior_payment_test=payment)
        if priority is False or tapped is True or eligible is False or (
                payment and payment['status'] != 'LEGAL'):
            status = 'REFUSED'
        elif priority is None or tapped is None or (stock is None and row.price):
            status = 'UNRESOLVED'
        elif status in ('EVALUATED', 'CONDITIONAL_TARGET'):
            totals = potential['alternatives'][0]['totals'] if potential else {}
            delta = sum(totals.values()) - row.price
            if payment:
                _require(payment['pool_after'].get('C', 0) + totals.get('C', 0)
                         <= model.MAX_QUANTITY, 'QUANTITY_LIMIT')
            report.update(delta_units=delta, remaining_units=None if stock is None else stock + delta,
                          pending_or_owned=_exposure(row, True, True))
        elif status == 'CHOICE_REQUIRED':
            report['on_each_available_choice'] = _exposure(row, True, True)
    return _seal(**report, status=status)


def _source(alias, subject, choice=None, palette=None):
    """A single prior-cost-free unit expressible by the interaction profile."""
    row = _get(subject)
    _require(row.price == 0 and row.pattern in ('fixed_colorless', 'unrestricted_color_choice',
             'commander_color_context_dependent') and
             (palette is None or row.pattern == 'commander_color_context_dependent'),
             'UNSUPPORTED_PAYMENT_SOURCE')
    status, potential = _potential(row, None, palette, choice)
    _require(status == 'EVALUATED', 'SUPPLY_COLOR')
    totals = potential['alternatives'][0]['totals']
    _require(len(totals) == 1 and sum(totals.values()) == 1, 'UNSUPPORTED_LOT')
    source = dict(id=alias, mana=next(iter(totals)))
    for event in _exposure(row, True, True):
        key = 'on_tap_damage' if event['when'] == 'PENDING_TRIGGER' else 'immediate_damage'
        _require(key not in source, 'MULTIPLE_DAMAGE_EFFECTS')
        source[key] = event['amount']
    return source


def _roles(funding, dual, utility):
    primary, sibling, paid = (_get(x) for x in (funding, dual, utility))
    _require(sibling in _siblings(paid) and paid.pattern == _UTILITY and paid.price == 1 and
             sibling.pattern == 'fixed_colorless', 'UNSUPPORTED_UTILITY_PAIR')
    return dict(plain=primary, dual=sibling, utility=paid)


def utility_path(steps, *, extra=False, eligible=True, priority=True,
                 target='opposing', target_tapped=False, target_subject=None, response_choice=None,
                 funding=data.BASE[0], dual=data.BASE[1], utility=data.BASE[2], choice=None, palette=None,
                 population_state=None, pool=None, allocation=None, uses=None):
    """Project conditional consequences on distinct assumed objects.

    A second instance of the external producer can be supplied as 'extra'.
    Target attribution is optional. The default is an abstract opposing C source.
    """
    from . import procedure

    q = json.loads(contract.owned(dict(
        steps=steps, extra=extra, eligible=eligible, priority=priority, target=target,
        target_tapped=target_tapped, target_subject=target_subject,
        response_choice=response_choice, funding=funding,
        dual=dual, utility=utility, choice=choice, palette=palette, pool=pool,
        population_state=population_state, allocation=allocation, uses=uses), limit=65536))
    _require(type(extra) is bool and type(steps) is list, 'BAD_PLAN')
    roles = _roles(funding, dual, utility)
    producer = roles['plain']
    if producer.price:
        _require(producer.pattern == 'swamp_count_dependent' and not extra
                 and choice is None and palette is None, 'UNSUPPORTED_PAID_PRODUCTION')
        status, result = _potential(producer, q['population_state'], None, None)
        amount = None if status != 'EVALUATED' else result['alternatives'][0]['totals']['B']
        plain = dict(id='plain', mana='B', price=producer.price, amount=amount)
        if allocation is not None:
            plain['allocation'] = q['allocation']
    else:
        _require(population_state is None and allocation is None, 'UNEXPECTED_PAYMENT_CONTEXT')
        plain = _source('plain', funding, choice, q['palette'])
        result = None
    if uses is not None:
        plain['uses'] = q['uses']
    supplied = [plain, _source('dual', dual)]
    if extra:
        supplied.append(_source('extra', funding, choice, q['palette']))
    request = dict(sources=supplied, utility='dual', target=target, target_tapped=target_tapped,
                   eligible=eligible, priority=priority, steps=q['steps'])
    if pool is not None:
        request['pool'] = q['pool']
    production_trace = result
    if target_subject is None:
        _require(response_choice is None, 'NO_TARGET_ABILITY')
    else:
        observed = roles['target'] = _get(target_subject)
        request['target_mana'] = None
        _require(observed.pattern not in (_UTILITY, _TRIGGER), 'TARGET_MANA_SUBJECT_REQUIRED')
        if observed.pattern == 'fixed_colorless':
            request['target_mana'] = 'C'
        if response_choice is not None:
            _require(observed.pattern == 'unrestricted_color_choice' and
                     response_choice in scenario.COLORS, 'UNSUPPORTED_RESPONSE_ABILITY')
            request['target_mana'] = response_choice
        if 'respond:B' in steps:
            _require(observed.pattern in ('fixed_colorless', 'unrestricted_color_choice'),
                     'UNSUPPORTED_RESPONSE_ABILITY')
        if observed.exposure:
            request['target_immediate_damage'] = observed.exposure
        triggers = _exposure(observed, True, False)
        _require(len(triggers) <= 1, 'MULTIPLE_TARGET_TRIGGERS')
        if triggers:
            request['target_on_tap_damage'] = triggers[0]['amount']
    result = procedure.evaluate(request)
    return _seal(
        request=q, premises=request, production_trace=production_trace, bindings={k: _reference(r) for k, r in roles.items()},
        witness=result, scope='CONDITIONAL_ONLY', guaranteed_denial='NOT_ESTABLISHED',
        authority='NO_GAMEPLAY_OR_CARD_ADMISSION')


def family(*, extra=False, index=None, funding=data.BASE[0], dual=data.BASE[1],
           utility=data.BASE[2]):
    """Activation-only comparison under declared priority. Resolution is separate."""
    from . import options

    _require(type(extra) is bool, 'BAD_EXTRA')
    roles = _roles(funding, dual, utility)
    _require(roles['plain'].pattern == 'fixed_colorless', 'OUTSIDE_FAMILY_SLICE')
    controlled = ['plain', 'dual'] + (['extra'] if extra else [])
    objects = [dict(id=key, controller='A', zone='battlefield', tapped=False)
               for key in controlled]
    objects.append(dict(id='opposing', controller='B', zone='battlefield',
                        types=['Land'], tapped=False))
    objects.append(dict(id='sink', controller='A', zone='battlefield', tapped=False))
    actions = []
    for alias in controlled:
        source = _source(alias, dual if alias == 'dual' else funding)
        _require(set(source) == {'id', 'mana'}, 'UNMODELED_EFFECT')
        definition = dict(version='mechanical-output-v1', cost='{T}', choices={}, policies={},
                          outputs=[dict(id='unit', kind=source['mana'],
                                        quantity=dict(op='constant', value=1))])
        actions.append(dict(id='tap_' + alias, object=alias, kind='produce', definition=definition))
    actions.extend([
        dict(id='utility', kind='activate', object='dual', stack=True,
             cost=['{' + str(roles['utility'].price) + '}'],
             extra=[dict(op='tap', objects=['dual'])],
             targets=[dict(object='opposing', zone='battlefield',
                           where=[{'field': 'types', 'is': 'Land'}])],
             effects=[dict(op='tap', object='opposing')]),
        dict(id='spend', kind='activate', object='sink', cost=['{1}'])])
    request = dict(version='mechanical-families-v1', horizon=1, root=dict(
        version='mechanical-transitions-v1', actor='A', state=dict(objects=objects),
        actions=actions, pool=[], passes='none',
        objective=dict(depth=4, required=[], mana={'C': 1}, budget=256)))
    result = options.compare(request, ['utility', 'spend'], 4, settled=False,
                             preferences=['utility', 'spend'], index=index)
    return _seal(
        request=request, bindings={k: _reference(r) for k, r in roles.items()},
        result=result, scope='ANNOUNCEMENT_ONLY_TARGET_ASSUMED_NO_INTERFERENCE',
        authority='NO_GAMEPLAY_OR_CARD_ADMISSION')


def replay(operation, arguments, saved, *, expected_id):
    """Caller must retain the operation, arguments and result identity independently."""
    routes = {'analyze': analyze, 'utility_path': utility_path, 'family': family}
    _require(type(operation) is str and operation in routes and type(arguments) is dict and
             type(saved) is dict and type(expected_id) is str and saved.get('id') == expected_id,
             'EXPECTED_ID')
    expected = routes[operation](**json.loads(contract.owned(arguments)))
    contract.exact(expected, saved)
    return expected


def compare():
    """Controlled questions, with exact declarations in each returned witness."""
    unit = ['produce:plain']
    activated = unit + ['activate:plain']
    settle = ['pass:A', 'pass:B', 'resolve']
    return {
        'retain': utility_path(unit),
        'dual_tap': utility_path(['produce:dual']),
        'activate': utility_path(activated),
        'spent': utility_path(unit + ['spend:plain', 'activate:plain']),
        'restore': utility_path(unit + ['spend:plain', 'produce:extra', 'activate:extra'], extra=True),
        'ineligible': utility_path(activated, eligible=False),
        'closed': utility_path(['activate:plain'], priority=False),
        'tap': utility_path(activated + settle),
        'different_land': utility_path(activated + settle, target='another'),
        'response': utility_path(activated + ['pass:A', 'respond:B', 'pass:B', 'pass:A', 'resolve']),
        'lost': utility_path(activated + ['invalidate', *settle]),
        'replaced': utility_path(activated + ['replace', *settle]),
        'separate': utility_path(unit, funding='city-mana', choice='U'),
        'same': utility_path(unit, funding='citadel-color-choice', choice='U'),
        'alternate_payment': utility_path(activated, funding='city-mana', choice='R'),
        'tower_payment': utility_path(activated, funding='tower-mana', palette=['G'], choice='G'),
        'target_trigger': utility_path(activated + settle, target_subject='city-mana'),
        'target_no_trigger': utility_path(activated + settle, target_subject='citadel-color-choice'),
        'target_choice': utility_path(activated + ['pass:A', 'respond:B', 'pass:B', 'pass:A', 'resolve'],
                                      target_subject='citadel-color-choice', response_choice='W'),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['compare', 'inventory', 'analyze', 'family'])
    parser.add_argument('--subject')
    parser.add_argument('--stock', type=int)
    parser.add_argument('--population', type=int, choices=range(0, 65))
    parser.add_argument('--palette')
    parser.add_argument('--choice')
    parser.add_argument('--extra', action='store_true')
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    try:
        if args.extra and args.operation != 'family':
            parser.error('--extra belongs to family')
        context = (args.subject, args.stock, args.population, args.palette, args.choice)
        if args.operation != 'analyze' and any(x is not None for x in context):
            parser.error('subject context belongs to analyze')
        if args.operation == 'compare':
            data_rows = compare()
            if not args.full:
                print('Conditional historical projections. Default plain = Snow-Covered Wastes, '
                      'dual = Rishadan Port. Additional cases vary the producer or opposing land.')
                for key, row in data_rows.items():
                    witness = row['witness']
                    s = witness['state']
                    print(key, witness['status'], witness.get('reason') or '',
                          'lots', s['lots'], 'option now', s['option'],
                          'response mana', s['opponent_mana'], 'resolution', s['resolved'],
                          'pending', len(s['stack']), 'life A/B', s['life'], s['opponent_life'])
                print('Using dual for mana spends its tap. Using plain first leaves dual available. '
                      'An opponent can respond before the tap resolves, so mana denial is uncertain.')
                return 0
        elif args.operation == 'family':
            data_rows = family(extra=args.extra)
        elif args.operation == 'inventory':
            data_rows = inventory()
        else:
            state = None if args.population is None else dict(objects=[
                dict(id=f's{i}', controller='A', zone='battlefield', subtypes=['Swamp'])
                for i in range(args.population)])
            data_rows = analyze(args.subject, state=state, stock=args.stock,
                                palette=list(args.palette) if args.palette is not None else None,
                                choice=args.choice)
        print(contract.owned(data_rows).decode(), end='')
        return 0
    except ValueError:
        parser.exit(2, 'Unsupported or invalid research declaration.\n')


if __name__ == '__main__':
    raise SystemExit(main())
