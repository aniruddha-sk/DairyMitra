---
id: milk_rate
title_en: How to add or change the milk rate (litre × rate system)
title_mr: दूध दर कसा जोडायचा किंवा बदलायचा (लिटर × दर पद्धत)
title_hi: दूध दर कैसे जोड़ें या बदलें (लीटर × दर पद्धति)
roles: owner
keywords: milk rate add rate change rate update rate dudh dar dar kasa badlaycha rate kaise badle price per litre cow rate buffalo rate दूध दर दर जोडा दर बदला
---
@en
1. Menu → SYSTEM → **Milk rate**.
2. Under **Add new rate** choose the **from date**, the animal (cow or buffalo) and the rate in ₹ per litre, then tap **Add rate**.
3. A rate applies from its date until a newer rate starts. To change the price, add a new rate with the new start date; old entries keep the rate of their own date.
4. The list of existing rates can be deleted from the same page (only rates added by mistake).
How the amount is calculated: for each entry, litres × the rate valid on that entry's date. If a customer has a special rate (Customer-wise rate), that rate is used instead.
@mr
1. मेनू → SYSTEM → **दूध दर** उघडा.
2. **नवीन दर जोडा** मध्ये **पासून तारीख**, प्राणी (गायीचे / म्हशीचे दूध) आणि दर (₹/लिटर) भरा आणि **दर जोडा** दाबा.
3. दर त्याच्या तारखेपासून पुढचा नवीन दर लागू होईपर्यंत चालतो. दर बदलायचा असेल तर नवीन तारखेसह नवीन दर जोडा; जुन्या नोंदींना त्यांच्या तारखेचाच दर राहतो.
4. विद्यमान दर याच पानावरून काढता येतात (फक्त चुकून जोडलेले).
रक्कम कशी मोजली जाते: प्रत्येक नोंदीसाठी लिटर × त्या तारखेचा दर. ग्राहकाचा खास दर (Customer नुसार दूध दर) असल्यास तोच वापरला जातो.
@hi
1. मेनू → SYSTEM → **दूध दर** खोलें।
2. **नया दर जोड़ें** में **से तारीख**, पशु (गाय / भैंस का दूध) और दर (₹/लीटर) भरें और **दर जोड़ें** दबाएँ।
3. दर अपनी तारीख से अगले नए दर तक चलता है। दर बदलना हो तो नई तारीख के साथ नया दर जोड़ें; पुरानी एंट्री का दर उनकी तारीख वाला ही रहता है।
4. मौजूदा दर इसी पेज से हटाए जा सकते हैं (केवल गलती से जोड़े गए)।
रकम कैसे बनती है: हर एंट्री के लिए लीटर × उस तारीख का दर। ग्राहक का विशेष दर हो तो वही लगता है।

---
id: customer_rate
title_en: Customer-wise (special) milk rate
title_mr: ग्राहकनिहाय (खास) दूध दर
title_hi: ग्राहक-वार (विशेष) दूध दर
roles: owner
keywords: customer rate vendor special rate special rate customer wise rate fixed rate grahak dar khas dar ek grahakala vegla dar customer ka alag rate vendor rate Customer नुसार दूध दर
---
@en
1. Dashboard → **Customer-wise milk rate** (Vendor Special Milk Rate).
2. Select one or more customers (search by name or code, or Select all).
3. Enter the cow rate and/or buffalo rate and the **effective date**, then **Save**.
The special rate applies from that date. An empty cow or buffalo rate falls back to the normal rate. Rates set for the litre-rate system and for the FAT/SNF system are kept separately; a FAT/SNF fixed rate ignores FAT and SNF.
@mr
1. Dashboard → **Customer नुसार दूध दर** उघडा.
2. एक किंवा अधिक ग्राहक निवडा (नाव/कोडने शोधा किंवा सर्व निवडा).
3. गाय आणि/किंवा म्हैस दर आणि **Effective Date** भरून **Save** करा.
खास दर त्या तारखेपासून लागू होतो. गाय किंवा म्हैस दर रिकामा ठेवल्यास सामान्य दर लागतो. लिटर-दर पद्धतीचे आणि FAT/SNF पद्धतीचे ग्राहक दर वेगळे ठेवले जातात; FAT/SNF मधील निश्चित दर FAT व SNF विचारात घेत नाही.
@hi
1. Dashboard → **ग्राहक-वार दूध दर** खोलें।
2. एक या ज़्यादा ग्राहक चुनें (नाम/कोड से खोजें या सभी चुनें)।
3. गाय और/या भैंस का दर और **Effective Date** भरकर **Save** करें।
विशेष दर उस तारीख से लागू होता है। गाय या भैंस का दर खाली हो तो सामान्य दर लगता है। लीटर-दर और FAT/SNF के ग्राहक दर अलग रखे जाते हैं; FAT/SNF का निश्चित दर FAT और SNF नहीं देखता।

---
id: wrong_rate
title_en: Troubleshooting a wrong or zero milk rate
title_mr: चुकीचा किंवा शून्य दूध दर — काय तपासावे
title_hi: गलत या शून्य दूध दर — क्या जाँचें
roles: owner
keywords: wrong rate rate zero amount zero incorrect rate amount wrong rate galat dar chukicha dar rakkam chukichi 0 rupaye rate not applied problem
---
@en
- Amount is ₹0: no milk rate exists for that milk type on or before the entry's date. Add a rate with an earlier **from date** in Milk rate.
- Amount uses an old price: the new rate's from date is after the entry date. Rates apply by the entry's date, not by today.
- One customer gets a different price: check Customer-wise milk rate for that customer.
- FAT/SNF mode: see "FAT/SNF rate not found".
@mr
- रक्कम ₹0: त्या दूध प्रकारासाठी नोंदीच्या तारखेला किंवा आधी दूध दर नाही. 'दूध दर' मध्ये आधीची **पासून तारीख** देऊन दर जोडा.
- जुना दर लागतो: नवीन दराची पासून तारीख नोंदीच्या तारखेनंतरची आहे. दर नोंदीच्या तारखेनुसार लागतो, आजच्या नाही.
- एका ग्राहकाला वेगळा दर: त्या ग्राहकाचा 'Customer नुसार दूध दर' तपासा.
- FAT/SNF पद्धत: "FAT/SNF दर सापडत नाही" पहा.
@hi
- रकम ₹0: उस दूध प्रकार के लिए एंट्री की तारीख पर या पहले कोई दर नहीं है। 'दूध दर' में पहले की **से तारीख** के साथ दर जोड़ें।
- पुराना दर लग रहा है: नए दर की तारीख एंट्री की तारीख के बाद की है। दर एंट्री की तारीख से लगता है, आज से नहीं।
- एक ग्राहक का दर अलग: उस ग्राहक का ग्राहक-वार दूध दर देखें।
- FAT/SNF मोड: "FAT/SNF दर नहीं मिला" देखें।

---
id: food_sack_rate
title_en: How to add or update food sack (feed) rates
title_mr: खाद्य पोती (पेंड) दर कसा जोडायचा किंवा बदलायचा
title_hi: पशु आहार (दाना) दर कैसे जोड़ें या बदलें
roles: owner
keywords: food sack rate feed rate pend rate khadya dar sack price add sack type company name dana rate food rate update खाद्य दर पेंड दर
---
@en
1. Menu → SYSTEM → **Food sack rates**.
2. Under "add new food sack" enter the company / item name and the rate in ₹ per sack, then tap **Add**.
3. To change a price use **Update food sack rate**: choose the item, enter the new rate and save. Items no longer sold can be removed.
The rate is saved on each food sack entry, so later price changes do not change old entries.
@mr
1. मेनू → SYSTEM → **खाद्य दर** उघडा.
2. "नवीन खाद्य पोती जोडा" मध्ये कंपनीचे नाव आणि दर (₹ प्रति पोते) भरा आणि **जोडा** दाबा.
3. दर बदलण्यासाठी **खाद्य पोती दर अपडेट करा**: पोते निवडा, नवीन दर भरा आणि सेव्ह करा. न विकले जाणारे प्रकार काढता येतात.
प्रत्येक पेंड नोंदीवर तिचा दर सेव्ह होतो, त्यामुळे नंतर दर बदलला तरी जुन्या नोंदी बदलत नाहीत.
@hi
1. मेनू → SYSTEM → **पशु आहार दर** खोलें।
2. "नया पशु आहार जोड़ें" में कंपनी का नाम और दर (₹ प्रति बोरी) भरें और **जोड़ें** दबाएँ।
3. दर बदलने के लिए **दर अपडेट करें**: आइटम चुनें, नया दर भरें और सेव करें। जो आइटम अब नहीं बिकते उन्हें हटा सकते हैं।
हर एंट्री पर उसका दर सेव होता है, इसलिए बाद में दर बदलने से पुरानी एंट्री नहीं बदलतीं।
