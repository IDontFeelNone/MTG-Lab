"""Thin explicit successor: native identity link, unchanged mechanical kernels."""
from __future__ import annotations

from dataclasses import dataclass
import json

from card_rules_pilot import contract as c
from . import candidate_mana as mana
from . import candidate_abilities as abilities
from .candidate_evidence_v2 import (CandidateEvidenceError, CandidateEvidenceInspector,
    load_candidate_evidence_inspector, implementation_identity, identity, require,
    _IMPORTED_IMPLEMENTATION)
from .rules_reasoning import CONTEXT_ID, load_rules_reasoner

VERSION = 'candidate-snapshot-interpretation-v1'
REPORT_BYTES = 65536
_HELPERS = ('candidate_mana._request','candidate_mana._recognize','candidate_mana._criteria',
    'candidate_abilities._request','candidate_abilities._materialize','candidate_abilities._reason',
    'rules_reasoning.load_rules_reasoner','RulesReasoner.assess')


def _request(raw):
    try:
        value = json.loads(c.owned(raw, limit=8192))
        require(type(value) is dict and set(value) == {'mode','card_id','printing_id','evidence_id','reasoning'}
            and value['mode'] in ('WHOLE_FIELD','SEGMENTED'), 'closed successor request required', 'INVALID_INPUT')
        abilities._request({k:v for k,v in value.items() if k!='mode'})
        return value
    except CandidateEvidenceError: raise
    except (ValueError,TypeError,KeyError,RecursionError,UnicodeError):
        raise CandidateEvidenceError('INVALID_INPUT','bounded native premise request required') from None


@dataclass(frozen=True, init=False)
class CandidateSnapshotInterpreter:
    _inspector: CandidateEvidenceInspector
    _review_root: object
    _implementation: str

    def assess(self, raw):
        request = _request(raw)
        require(implementation_identity() == self._implementation == _IMPORTED_IMPLEMENTATION,
                'successor implementation changed', 'IMPLEMENTATION_MISMATCH')
        try:
            reasoner = load_rules_reasoner(review_root=self._review_root, expected_context_id=CONTEXT_ID)
            inspection = self._inspector.inspect(**{k:request[k] for k in ('card_id','printing_id','evidence_id')}).to_dict()
            evidence = {k:v for k,v in inspection.items() if k!='text'}
            material = dict(status=inspection['status'], field=None, regions=[], segments=[], dependencies=None,
                diagnostics=inspection['conditions'], coverage=dict(byte_accounting=dict(status='NOT_AVAILABLE'),
                    total_ability_count=None,card_mechanical_completeness='NOT_ESTABLISHED'))
            whole = None
            if inspection['status'] == 'UNADMITTED_SOURCE_EVIDENCE':
                text = inspection['text']
                if request['mode'] == 'WHOLE_FIELD':
                    whole = mana._recognize(text)
                    if whole['status'] == 'SUPPORTED_COMPLETE':
                        material = abilities._materialize(text,evidence,self._implementation)
                        material['status'] = whole['status']
                    else:
                        # The old materializer verifies source accounting. Project
                        # its complete field into one unresolved whole-field region:
                        # whole-field refusal never exposes substring proposals.
                        accounted = abilities._materialize(text,evidence,self._implementation)
                        field=accounted['field']
                        region=dict(kind='UNRESOLVED',ordinal=0,value=text,span=field['span'],sha256=field['sha256'])
                        region['region_id']=identity('whole-field-refusal-region-v1',dict(
                            field_id=field['field_id'],implementation=self._implementation,**region))
                        coverage=dict(accounted['coverage'],established_local_subjects=0,
                            supported_mechanical_proposals=0,segmentation='INCOMPLETE',
                            unresolved_regions=1,unresolved_bytes=field['bytes'],total_ability_count=None)
                        material = dict(status=whole['status'],field=field,regions=[region],segments=[],
                            dependencies=None,diagnostics=whole['diagnostics'],coverage=dict(
                                coverage))
                else:
                    material = abilities._materialize(text,evidence,self._implementation)
            require(request['reasoning'] is None or bool(material['segments']),
                    'complete selected subject required for reasoning','INCOMPLETE_INTERPRETATION')
            native = abilities._reason(request['reasoning'],material,reasoner)
            body = dict(schema_version=VERSION, request=request, implementation_id=self._implementation,
                component_interfaces=list(_HELPERS), interpretation_policy=mana.POLICY_VERSION,
                segmentation_policy=abilities.POLICY, inspection=evidence, **material,
                whole_field_result=whole, native_conditional_reasoning=native,
                reasoning_basis='PENDING_READING_AND_EXPLICIT_SCOPE_HYPOTHESES_ONLY' if native else None,
                unresolved_characteristics=[*mana._GAPS,'cross_ability_effects','accepted_card_semantics'],
                authority=dict(mana._AUTHORITY),limitations=[
                    'Canonical/provider linkage does not admit text or semantics.',
                    'All written readings and local boundaries require independent review.',
                    'Native conclusions are conditional; legal activation and actual output remain unknown.',
                    'The factual snapshot retains its original factual-only capabilities.'])
            self._inspector._revalidate(inspection)
            return c.ReviewDocument._verified(c.seal(VERSION,body,'report_id'),limit=REPORT_BYTES)
        except CandidateEvidenceError: raise
        except (ValueError,OSError,KeyError,TypeError,RecursionError,UnicodeError):
            raise CandidateEvidenceError('INTERPRETATION_REFUSED','bounded native interpretation refused') from None

    def replay(self, raw, *, expected_report_id):
        try:
            value = c.parse_json(raw,limit=REPORT_BYTES)
            require(type(expected_report_id) is str and value['report_id']==expected_report_id,
                    'independently retained successor pin required','REPORT_ID_MISMATCH')
            result = self.assess(value['request'])
            c.exact(value,result.to_dict(),limit=REPORT_BYTES)
            return result
        except CandidateEvidenceError: raise
        except (ValueError,KeyError,TypeError):
            raise CandidateEvidenceError('INVALID_REPORT','fresh successor does not reproduce') from None

    def assess_many(self, requests):
        require(type(requests) is list and 0<len(requests)<=16,'bounded population required','COVERAGE_BUDGET')
        try:
            normalized=[_request(r) for r in json.loads(c.owned(requests,limit=131072))]
            require(len({c.canonical(r) for r in normalized})==len(normalized),'duplicate coverage request','INVALID_INPUT')
            counts, reports, refusals = {},[],[]
            for index,request in enumerate(normalized):
                try:
                    result=self.assess(request).to_dict(); status=result['status']
                    reports.append(dict(request_index=index,report_id=result['report_id'],
                        status=status,coverage=result['coverage']))
                except CandidateEvidenceError as error:
                    status='REFUSED';refusals.append(dict(request_index=index,code=error.code))
                counts[status]=counts.get(status,0)+1
            body=dict(schema_version='candidate-snapshot-coverage-v1',requests=normalized,
                implementation_id=self._implementation,evaluated_requests=len(normalized),counts=counts,
                reports=reports,refusals=refusals,coverage_scope='ONLY_EXPLICIT_REQUESTS_NOT_UNIQUE_CARDS_OR_CORPUS',
                authority=dict(mana._AUTHORITY))
            return c.ReviewDocument._verified(c.seal(body['schema_version'],body,'report_id'),limit=131072)
        except CandidateEvidenceError: raise
        except (ValueError,TypeError,KeyError,RecursionError,UnicodeError):
            raise CandidateEvidenceError('COVERAGE_BUDGET','bounded successor coverage required') from None

    def replay_coverage(self, raw, *, expected_report_id):
        try:
            value=c.parse_json(raw,limit=131072)
            require(type(expected_report_id) is str and value['report_id']==expected_report_id,
                    'independent coverage pin required','REPORT_ID_MISMATCH')
            result=self.assess_many(value['requests']);c.exact(value,result.to_dict(),limit=131072)
            return result
        except CandidateEvidenceError: raise
        except (ValueError,KeyError,TypeError):
            raise CandidateEvidenceError('INVALID_REPORT','fresh coverage does not reproduce') from None


def load_candidate_snapshot_interpreter(query, *, review_root, expected_context_id=CONTEXT_ID, **controls):
    """Native controls only; no saved inspection, arbitrary reader or callback."""
    load_rules_reasoner(review_root=review_root,expected_context_id=expected_context_id)
    result=object.__new__(CandidateSnapshotInterpreter)
    object.__setattr__(result,'_inspector',load_candidate_evidence_inspector(query,**controls))
    object.__setattr__(result,'_review_root',review_root)
    object.__setattr__(result,'_implementation',implementation_identity())
    require(result._implementation==_IMPORTED_IMPLEMENTATION,'packaged successor changed','IMPLEMENTATION_MISMATCH')
    return result
