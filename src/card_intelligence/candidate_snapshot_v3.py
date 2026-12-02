"""One source-verified assembly/replay path for two closed written effect families."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib

from card_rules_pilot import contract as c
from . import candidate_mana as tap
from . import candidate_abilities as old
from . import candidate_mana_families as families
from . import candidate_snapshot_v2 as previous
from . import candidate_snapshot as predecessor
from . import candidate_evidence_v2 as evidence
from .rules_reasoning import CONTEXT_ID, load_rules_reasoner

VERSION = 'candidate-snapshot-interpretation-v3'
POLICY = 'field-start-closed-mana-families-lf-opaque-stop-v3'
COVERAGE_VERSION = 'candidate-snapshot-coverage-v3'
REPORT_BYTES = 65536
_AUTHORITY = dict(tap._AUTHORITY,actual_payable_activation_cost='UNKNOWN',payment_feasibility='UNKNOWN',
    tap_eligibility='UNKNOWN',available_resources='UNKNOWN',payment_executed=False,
    actual_selected_color='UNKNOWN',effective_game_state_alternatives='UNKNOWN',choice_executed=False,
    color_choice_legality='NOT_ESTABLISHED',new_color_rules_verified=False)
_NEW_FILES = ('card_intelligence/candidate_mana_families.py',
              'card_intelligence/candidate_snapshot_v3.py')
_FATAL = frozenset(('EMPTY_FIELD', 'QUOTED_GRANTED_OR_REMINDER_CONTEXT',
    'UNSUPPORTED_SEPARATOR_OR_CONTROL', 'UNBALANCED_OR_NESTED_SYMBOL',
    'TRUNCATED_OR_UNSUPPORTED_END'))
_HELPERS = ('CandidateEvidenceInspector.inspect', 'CandidateEvidenceInspector._revalidate',
    'candidate_snapshot._request', 'CandidateSnapshotInterpreter.replay',
    'CandidateSnapshotInterpreter.assess_many', 'CandidateSnapshotInterpreter.replay_coverage',
    'candidate_mana_costs._recognize', 'candidate_mana_families.recognize_passage',
    'candidate_mana_families.passage_end', 'candidate_mana_families.witness_header', 'candidate_mana._span',
    'candidate_mana._criteria', 'candidate_abilities._tap_header',
    'candidate_abilities._materialize', 'candidate_abilities._reason',
    'load_rules_reasoner', 'RulesReasoner.assess')


def dependency_inventory():
    pins = previous.dependency_inventory()
    total = sum((evidence._ROOT/name).stat().st_size for name in pins)
    for name in _NEW_FILES:
        path = evidence._ROOT/name
        evidence.require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 524288,
            'bounded successor source required', 'IMPLEMENTATION_MISMATCH')
        with path.open('rb') as stream: raw = stream.read(524289)
        evidence.require(len(raw) <= 524288 and len(raw) == path.stat().st_size,
            'successor source changed during read', 'IMPLEMENTATION_MISMATCH')
        total += len(raw)
        pins[name] = hashlib.sha256(raw).hexdigest()
    evidence.require(len(pins) == 354 and len(pins) <= 384 and total <= 8*1024**2,
        'selected successor dependency budget/version mismatch', 'IMPLEMENTATION_MISMATCH')
    return pins


def implementation_identity():
    return evidence.identity('candidate-mana-color-choice-implementation-v1', dict(files=dependency_inventory()))


def _current(expected):
    evidence.require(implementation_identity() == expected == _IMPORTED_IMPLEMENTATION,
        'successor implementation changed', 'IMPLEMENTATION_MISMATCH')


def _ranges(text, accounted):
    """One boundary loop, independent of the selected supported effect family."""
    if set(accounted['diagnostics']) & _FATAL:
        return [(0,len(text),'UNRESOLVED')], list(accounted['diagnostics'])
    regions, start, count = [], 0, 0
    while True:
        end = families.passage_end(text,start)
        if end is None:
            if count and families.witness_header(text,start) is not None:
                return [*regions,(start,len(text),'UNRESOLVED')], ['OPAQUE_REMAINDER_NOT_SEGMENTED']
            return [(0,len(text),'UNRESOLVED')], ['UNSUPPORTED_OR_UNCERTAIN_PREFIX']
        if end != len(text) and (text[end]!='\n' or families.witness_header(text,end+1) is None):
            return [(0,len(text),'UNRESOLVED')], ['UNCERTAIN_CONTINUATION_OR_SEPARATOR']
        evidence.require(families.recognize_passage(text[start:end])['status']=='SUPPORTED_COMPLETE',
            'complete actual passage required', 'IMPLEMENTATION_MISMATCH')
        count += 1
        evidence.require(count <= old.MAX_SEGMENTS, 'subject count exceeds bound', 'RESOURCE_BUDGET')
        regions.append((start,end,'SUPPORTED_ABILITY'))
        if end == len(text): return regions, []
        regions.append((end,end+1,'SEPARATOR')); start=end+1


def _materialize(text, proof, implementation, *, whole=False):
    # This is always the COMPLETE unmodified original field. The predecessor
    # supplies bounded accounting, global safety checks and its existing cases.
    accounted = old._materialize(text,proof,implementation)
    field = accounted['field']
    recognition = families.recognize_passage(text) if whole else None
    if whole:
        supported = recognition['status']=='SUPPORTED_COMPLETE' and not set(accounted['diagnostics']) & _FATAL
        ranges = [(0,len(text),'SUPPORTED_ABILITY' if supported else 'UNRESOLVED')]
        diagnostics = recognition['diagnostics'] if not set(accounted['diagnostics']) & _FATAL else accounted['diagnostics']
    else:
        ranges, diagnostics = _ranges(text,accounted)
    regions, segments = [], []
    for ordinal,(start,end,kind) in enumerate(ranges):
        literal = text[start:end]
        region = dict(kind=kind,ordinal=ordinal,value=literal,span=tap._span(text,start,end),
            sha256=hashlib.sha256(literal.encode()).hexdigest())
        region['region_id'] = evidence.identity('candidate-text-region-v3',dict(
            field_id=field['field_id'],policy=POLICY,implementation=implementation,**region))
        regions.append(region)
        if kind!='SUPPORTED_ABILITY': continue
        sid = evidence.identity('candidate-ability-segment-v3',dict(field_id=field['field_id'],
            evidence=proof,ordinal=len(segments),span=region['span'],sha256=region['sha256'],
            policy=POLICY,implementation=implementation))
        reading = families.recognize_passage(literal)
        proposal = reading['proposal']
        relative = deepcopy(proposal['spans'])
        for span in proposal['spans'].values():
            span['start']+=region['span']['start'];span['end']+=region['span']['start']
        criteria = tap._criteria(proposal)
        criteria['evidence_refs'] = dict(selected_passage=dict(field_id=field['field_id'],span=region['span']),
            full_oracle_field=dict(field_id=field['field_id'],span=field['span']),retained_rules_context=CONTEXT_ID)
        before = dict(kind='FIELD_START') if start==0 else dict(
            kind='PRECEDING_SUPPORTED_PASSAGE_AND_LF',separator_span=tap._span(text,start-1,start))
        after = dict(kind='FIELD_END') if end==len(text) else dict(kind='LF_AND_SUPPORTED_COST_HEADER',
            separator_span=tap._span(text,end,end+1),header_span=tap._span(text,end+1,families.witness_header(text,end+1)))
        segments.append(dict(segment_id=sid,ordinal=len(segments),region_id=region['region_id'],
            mechanical_family=reading['family_id'],interpretation_policy=reading['policy_id'],
            family_contract=reading['contract_version'],
            identity_scope='LOCAL_PENDING_SUBJECT_NOT_CANONICAL_ABILITY',
            boundary=dict(status='SUPPORTED_WRITTEN_BOUNDARY_REQUIRES_REVIEW',before=before,after=after),
            proposal=proposal,review_criteria=criteria,transformation=dict(
                operation='SEGMENT_UTF8_OFFSETS_PLUS_ORIGINAL_FIELD_START',relative_spans=relative,
                original_field_start=region['span']['start'])))
    evidence.require(len(regions)<=old.MAX_REGIONS and len(segments)<=old.MAX_SEGMENTS and
        sum(r['kind']=='UNRESOLVED' for r in regions)<=old.MAX_UNRESOLVED,
        'region count exceeds bound','RESOURCE_BUDGET')
    position=0
    for region in regions:
        evidence.require(region['span']['start']==position,'source accounting gap or overlap','ACCOUNTING_MISMATCH')
        position=region['span']['end']
    reconstructed=''.join(r['value'] for r in regions).encode()
    evidence.require(position==field['bytes'] and reconstructed==text.encode(),
        'exact original field reconstruction required','ACCOUNTING_MISMATCH')
    unresolved=[r['region_id'] for r in regions if r['kind']=='UNRESOLVED']
    complete=bool(segments) and not unresolved
    coverage=dict(accounted['coverage'],established_local_subjects=len(segments),
        supported_mechanical_proposals=len(segments),unresolved_regions=len(unresolved),
        unresolved_bytes=sum(len(r['value'].encode()) for r in regions if r['kind']=='UNRESOLVED'),
        segmentation='COMPLETE_SUPPORTED_WRITTEN_FAMILY' if complete else 'INCOMPLETE',
        total_ability_count=len(segments) if complete else None)
    dependencies=dict(field_id=field['field_id'],segment_ids=[s['segment_id'] for s in segments],
        unresolved_region_ids=unresolved,surrounding_effects='UNKNOWN',independent_abilities='NOT_ESTABLISHED',
        scope_hypothesis_required=bool(segments) and (len(segments)>1 or bool(unresolved)))
    dependencies['dependency_id']=evidence.identity('candidate-cross-ability-context-v3',dependencies)
    status='SUPPORTED_SEGMENTATION' if complete else 'PARTIAL_SEGMENTATION' if segments else 'UNRESOLVED'
    if whole: status='SUPPORTED_COMPLETE' if complete else recognition['status'] if recognition['status']!='SUPPORTED_COMPLETE' else 'UNRESOLVED'
    return dict(status=status,field=field,regions=regions,segments=segments,coverage=coverage,
        dependencies=dependencies,diagnostics=diagnostics), recognition


@dataclass(frozen=True,init=False)
class CandidateSnapshotInterpreterV3:
    _inspector: evidence.CandidateEvidenceInspector
    _review_root: object
    _implementation: str

    # These predecessor routines call self.assess/self.assess_many freshly and
    # perform exact independent-pin replay; no historical report is reinterpreted.
    replay = predecessor.CandidateSnapshotInterpreter.replay
    replay_coverage = predecessor.CandidateSnapshotInterpreter.replay_coverage

    def assess(self, raw):
        try: request=predecessor._request(raw)
        except evidence.CandidateEvidenceError: raise
        except (ValueError,TypeError,KeyError,RecursionError,UnicodeError) as error:
            raise evidence.CandidateEvidenceError(getattr(error,'code','INVALID_INPUT'),
                'bounded closed successor request required') from None
        _current(self._implementation)
        try:
            reasoner=load_rules_reasoner(review_root=self._review_root,expected_context_id=CONTEXT_ID)
            inspected=self._inspector.inspect(**{k:request[k] for k in ('card_id','printing_id','evidence_id')}).to_dict()
            proof={k:v for k,v in inspected.items() if k!='text'}
            material=dict(status=inspected['status'],field=None,regions=[],segments=[],dependencies=None,
                diagnostics=inspected['conditions'],coverage=dict(byte_accounting=dict(status='NOT_AVAILABLE'),
                    total_ability_count=None,card_mechanical_completeness='NOT_ESTABLISHED'))
            recognition=None
            if inspected['status']=='UNADMITTED_SOURCE_EVIDENCE':
                material,recognition=_materialize(inspected['text'],proof,self._implementation,
                    whole=request['mode']=='WHOLE_FIELD')
            evidence.require(request['reasoning'] is None or bool(material['segments']),
                'complete selected subject required for reasoning','INCOMPLETE_INTERPRETATION')
            native=old._reason(request['reasoning'],material,reasoner)
            body=dict(schema_version=VERSION,request=request,implementation_id=self._implementation,
                interpretation_policy=families.VERSION,segmentation_policy=POLICY,component_interfaces=list(_HELPERS),
                predecessor_implementation_id=evidence._IMPORTED_IMPLEMENTATION,inspection=proof,**material,
                whole_field_result=recognition,family_contract=families.VERSION,supported_effect_families=list(families.FAMILIES),
                choice_policy=families.POLICY,native_conditional_reasoning=native,
                reasoning_basis='PENDING_READING_AND_EXPLICIT_SCOPE_HYPOTHESES_ONLY' if native else None,
                unresolved_characteristics=[*tap._GAPS,'actual_payable_activation_cost','payment_feasibility',
                    'tap_eligibility','cost_modifiers','current_available_resources','cross_ability_effects','accepted_card_semantics',
                    'actual_selected_color','effective_game_state_alternatives','choice_legality','strategic_usefulness'],
                authority=dict(_AUTHORITY),limitations=[
                    'Numeric cost is a pending written requirement, not a color or an executable payable cost.',
                    'Future written output supplies no present payment resources, including its own cost.',
                    'No resource-efficiency, net-mana or strategic-value calculation is performed.',
                    'Boundaries, component readings and native hypothetical conclusions require review.',
                    'W/U/B/R/G expansion is pending policy interpretation, not newly verified color rules.',
                    'General color definitions and applicable choice procedures require future rules coverage.',
                    'One output unit and five alternatives never establish five mana or an actual selection.'])
            self._inspector._revalidate(inspected);_current(self._implementation)
            try: return c.ReviewDocument._verified(c.seal(VERSION,body,'report_id'),limit=REPORT_BYTES)
            except c.PilotError:
                raise evidence.CandidateEvidenceError('REPORT_BUDGET','bounded successor report required') from None
        except evidence.CandidateEvidenceError: raise
        except (ValueError,OSError,KeyError,TypeError,AttributeError,RecursionError,UnicodeError) as error:
            raise evidence.CandidateEvidenceError(getattr(error,'code','INTERPRETATION_REFUSED'),
                'bounded native successor refused') from None

    def assess_many(self, requests):
        _current(self._implementation)
        result=predecessor.CandidateSnapshotInterpreter.assess_many(self,requests).to_dict()
        result.pop('report_id');result['schema_version']=COVERAGE_VERSION
        result['authority']=dict(_AUTHORITY)
        result['interpretation_policy']=families.VERSION;result['segmentation_policy']=POLICY
        _current(self._implementation)
        return c.ReviewDocument._verified(c.seal(COVERAGE_VERSION,result,'report_id'),limit=old.COVERAGE_BYTES)


def load_candidate_snapshot_interpreter_v3(query, *, review_root, expected_context_id=CONTEXT_ID, **controls):
    """Native Candidate Evidence V2 controls; no raw-text/report intake."""
    load_rules_reasoner(review_root=review_root,expected_context_id=expected_context_id)
    result=object.__new__(CandidateSnapshotInterpreterV3)
    object.__setattr__(result,'_inspector',evidence.load_candidate_evidence_inspector(query,**controls))
    object.__setattr__(result,'_review_root',review_root)
    object.__setattr__(result,'_implementation',implementation_identity())
    _current(result._implementation)
    return result


_IMPORTED_IMPLEMENTATION=implementation_identity()
