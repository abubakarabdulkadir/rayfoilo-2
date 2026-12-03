const fs = require('fs');

const logoB64File = 'C:/Users/USER PC/.gemini/antigravity/brain/e5d8d976-445b-4f9e-ae91-d5289a6d5686/logo_b64.js';
const logoData = fs.readFileSync(logoB64File, 'utf8');
const match = logoData.match(/'(data:image\/[^']+)'/);
const logoUri = match ? match[1] : '';

const template = fs.readFileSync('C:/Users/USER PC/.gemini/antigravity/scratch/rayfolio/template.html', 'utf8');
const finalHtml = template.split('__RAYFOLIO_LOGO_URI__').join(logoUri);

fs.writeFileSync('C:/Users/USER PC/.gemini/antigravity/brain/e5d8d976-445b-4f9e-ae91-d5289a6d5686/rayfolio_app.html', finalHtml, 'utf8');
fs.writeFileSync('C:/Users/USER PC/.gemini/antigravity/scratch/rayfolio/index.html', finalHtml, 'utf8');

console.log('Successfully generated rayfolio_app.html and index.html! Size: ' + finalHtml.length + ' bytes');
