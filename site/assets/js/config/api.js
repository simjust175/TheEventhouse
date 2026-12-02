/* Where the enquiry form sends submissions.
   ''  = same origin (the backend in server/ serves this website). Otherwise the backend's https origin,
   e.g. 'https://studio.example.ch' — and that backend must list this site's origin in TEH_PUBLIC_ORIGINS. */
window.TEH_API = { base: '' };
