const filters=document.querySelector('.filters')
filters.hidden=false
for(const button of filters.children)button.onclick=()=>{
 for(const b of filters.children)b.setAttribute('aria-pressed',String(b===button))
 for(const card of document.querySelectorAll('#library .card'))card.hidden=button.dataset.show!=='all'&&button.dataset.show!==card.dataset.kind
}
