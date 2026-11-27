import {sourceLabel} from './guidePresentation.js'
export function citationSourceLabel(item,compact=false){return item?.source_type||compact?sourceLabel(item?.source_type):''}
export function proposalSources(proposal,fallback=[]){return Array.isArray(proposal?.citations)?proposal.citations:Array.isArray(fallback)?fallback:[]}
