/** Questions shown on the home page and on How it works. */
export const FAQ: { q: string; a: string }[] = [
  {
    q: 'What is the "true total"?',
    a: 'It is what you would actually pay, in ringgit: the item price after the shop\'s public discount and voucher, '
      + 'plus SST (8%) and delivery to Malaysia. Prices from Taobao (yuan) and AliExpress are converted at a live '
      + 'exchange rate, shown under the results with the time it was updated.',
  },
  {
    q: 'Which platforms does Pricee compare?',
    a: 'Shopee, Lazada, Taobao and AliExpress. You can type a product name, paste a Shopee or Lazada product link, '
      + 'or search with a photo (on a computer you can also drag one onto the page or paste it). TikTok Shop is '
      + 'not supported because it has no product search on the web in Malaysia.',
  },
  {
    q: 'How do you know it is the same product?',
    a: 'Pricee compares the photos (CLIP) and titles (a sentence-embedding model), the specifications, and the '
      + 'brand and model code. Strong matches can be recommended; possible matches are shown for you to check; '
      + 'different model numbers or sizes (for example 10,000 vs 20,000 mAh) are never treated as the same product.',
  },
  {
    q: 'How does photo search work?',
    a: 'Your photo is identified with Google Cloud Vision (the technology behind Google Lens) when it is set up, '
      + 'otherwise with Pricee\'s own image index. If the name is wrong, pick another one under "Not right? Try". '
      + 'The photo is only used for that search and is not stored.',
  },
  {
    q: 'Is shipping exact?',
    a: 'When a listing shows its delivery fee, Pricee uses it. Otherwise shipping is estimated from published '
      + 'courier and forwarder rates and labelled "estimated". Check the final fee at checkout.',
  },
  {
    q: 'Do you include my own vouchers?',
    a: 'Pricee applies vouchers anyone can see on the listing. Vouchers in your own account (coins, bank promos, '
      + 'new-user deals) are private, so you can add them under "My vouchers" on the results page; they stay on '
      + 'this device.',
  },
];
