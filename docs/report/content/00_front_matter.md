# ACKNOWLEDGEMENT

First and foremost, I would like to express my sincere gratitude to my project supervisor, Ms Noor Zuhaili Mhmd Yasin, for her guidance, patience and constructive feedback throughout both parts of this Final Year Project. Her comments on the proposal, the two project documentations and the pre-viva poster shaped the direction and the quality of Pricee.

I would also like to thank my class lecturer, Ms Sarasvathi Nagalingham, for the Project I lectures on drafting the proposal and the documentation, and all the lecturers of the Faculty of Data Science and Information Technology, INTI International University, whose teaching in software engineering, artificial intelligence and web development made this project possible.

My thanks also go to the 47 online shoppers who answered the Pricee user survey. Their answers about how they compare prices, and what they find difficult about cross-border purchases, defined the requirements of the system.

Finally, I am grateful to my family and friends for their encouragement and support during the long hours of development, testing and writing.

# ABOUT THE AUTHOR

![](private/author_photo_about.png){width=1.6}

**Dwalton Voo Jia Leung** (Student ID I22022853) is a final-year student of the Bachelor of Computer Science (Hons) (BCSI) programme at the Faculty of Data Science and Information Technology, INTI International University. He can be contacted at I22022853@student.newinti.edu.my.

His interests lie where artificial intelligence meets everyday software: applying pre-trained vision and language models to practical problems, and building full-stack applications that people can use on their phones. Pricee brings these interests together. It combines CLIP image embeddings, sentence-transformer text embeddings and rule-based checks to recognise the same product across Shopee, Lazada, TikTok Shop, Taobao and AliExpress, a landed-cost engine that converts and totals every price in ringgit, buying advice whose facts are decided by rules and only worded by a language model, and a single TypeScript code base that runs as both a web application and an Android application in English, Malay and Chinese.

Through this project he gained practical experience in requirements gathering through surveys, asynchronous Python services with FastAPI, browser automation, machine-learning evaluation with precision, recall and F1, and cross-platform mobile development with Expo. He hopes to continue working on applied AI and software engineering after graduation.

[TO FILL: check this paragraph and personalise it (career goals, achievements) before submission]

# ABSTRACT

Malaysian online shoppers buy from domestic marketplaces such as Shopee, Lazada and TikTok Shop and from cross-border marketplaces such as Taobao and AliExpress, but the same product appears under different names, photos and specifications on each, and the displayed price leaves out shipping, sales and service tax (SST), vouchers and currency conversion. Existing tools do not close this gap: Google Shopping does not cover the Malaysian marketplaces, iPrice covers neither the Chinese platforms nor landed cost, and cashback services such as ShopBack do not compare products at all. This project developed Pricee, an AI cross-platform product matching and price comparison system. A shopper types a product name, pastes or shares a Shopee, Lazada or TikTok Shop link, or uploads a photo; Pricee searches five marketplaces in parallel, decides which listings are the same product with a multi-modal score (CLIP image similarity 40%, MiniLM title similarity 30%, specification 20% and brand/model 10%) refined by model-code and size rules, and ranks the matches by their true landed cost in ringgit. Photos are named with Google Cloud Vision Web Detection, with a FAISS index and CLIP zero-shot labels as fallbacks. The top results are then explained with review insights and buying advice whose facts are decided by rules and only reworded by a language model (a local Qwen2.5 model, or Claude when available), and a strong match priced far below the others is flagged as too cheap to recommend. On 173 hand-labelled product pairs the matcher reached a cross-validated F1 score of 0.74, 0.08 higher than without the rules; 177 landed costs from live searches agreed with an independent recalculation to the cent, and live comparisons of the five marketplaces took a median of 10.1 seconds. Pricee runs as a web application and an Android application from one code base, in English, Malay and Chinese, and requires no account.

**Keywords:** product matching, price comparison, landed cost, CLIP, multi-modal AI, review summarisation, Malaysian e-commerce
