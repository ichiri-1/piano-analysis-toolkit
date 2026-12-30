const mxTemplate="<!doctype html>"+document.documentElement.outerHTML;

const defaultSong=JSON.parse(document.getElementById('defaultSong').textContent)
let song=defaultSong,rawSong=defaultSong,BARS=song.bars,END=BARS*48,BPM=song.bpm,keyBars=[],data=[],original=[]
const $=s=>document.getElementById(s),c=$('cv'),ctx=c.getContext('2d'),hands=[$('right'),$('left')],colors=['#68e1cc','#80b9ff'],keys=[],names='ドレミファソラシ'.split('');names.splice(3,2,'ファ');
for(let n=21;n<=96;n++)if([0,2,4,5,7,9,11].includes(n%12))keys.push(n)
let pos=0,playing=false,ac,last=0,idx=0,bus,pre=0,tempo=22;
let playNotes=[],guideNotes=[],guideEnabled=true
