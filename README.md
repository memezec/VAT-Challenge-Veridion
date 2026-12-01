# VAT Identifier Discovery Challenge Notes

First idea: Brute force checker, maybe the obvious solution 

How many code there are? We have 7 digits + 2 digits checksum, so 10^7 and with the two types of valid checksums : 20 million codes

20 million possible codes? Are these too many? Considering the total number of companies in the csv is 5 million, 2.18 million VAT registrations nationally, even in the base case where I would have every number for every company and because a wrong number is far worse than a missing one, I would still have to verify with HMRC. So it seems that i have to acces HMRC anyway and brute force is not even x10 than the number I already have to look at. This solution would also make sure I find all VAT codes. I dont believe anything can beat enumerating as it basically has the highest coverage and highest accuracy. Also at the end I would have to match the names with Companies House records.

Whats the rate limit? Found this [https://developer.service.hmrc.gov.uk/api-documentation/docs/reference-guide#rate-limiting](https://developer.service.hmrc.gov.uk/api-documentation/docs/reference-guide#rate-limiting)
”*throttle of 3 requests per second*” but they say we can contact them to raise the limit 

(” *Applications that legitimately need a higher rate must contact the HMRC Software Developer Support Team to discuss design and have the limit raised*”)
Maybe because of the fact that in many countries a list like this is already public (Romania,France Poland etc), the VAT number doesn't seem to be sensitive in itself, and its the way the law is structured HMRC is not allowed to publish them. For this reason i belive they might be more tolerant, altough I’m not sure if this is a gray area.

Maybe brute force is the answer, even found a company that claims they reduced the search to 18million and from the looks of it they may be crafting and checking the VAT numbers. They even admit that the source is HMRC directly: [https://knowledge.opencorporates.com/knowledge-base/gb-vat-code/](https://knowledge.opencorporates.com/knowledge-base/gb-vat-code/)

I cant find any clear indication that brute forcing is forbidden in their terms of use other than the default rate limit.

So from what its worth, brute force may be a feasible answer and as for the downsides there is some delay as one can imagine as even they state that. Although I think depends on what kind of update happened. If one vat got removed, the database has be rechecked by only querying the known VAT codes(2 million) so very small delay, but if there (is a new company with a) new VAT then it would take just as long as it takes to brute force all the database from the start (almost).   

I have tried implementing a brute force algorithm but hit a dead end: I need to be authorized to have access to the real data trough their API

What about using their free webpage, maybe try using selenium, at least for the purpose of this project. Well I tested this theory and got the first result:

```cpp
[1/150] checking GB186782609... error:TimeoutException
[2/150] checking GB461422766... valid ELEGANZE LIMITED
[3/150] checking GB374485520... not_found
[4/150] checking GB171958434... not_found
[5/150] checking GB990682131... not_found
[6/150] checking GB053322505... not_found
[7/150] checking GB157194644... not_found
[8/150] checking GB390340370... not_found
[9/150] checking GB941613045... not_found
[10/150] checking GB914260100... not_found
[11/150] checking GB369838040... not_found
[12/150] checking GB988623894... not_found
[13/150] checking GB010903232... not_found
[14/150] checking GB709029483... not_found
[15/150] checking GB466190827... not_found
[16/150] checking GB361236615... not_found
[17/150] checking GB171480471... not_found
[18/150] checking GB637412347... not_found
[19/150] checking GB602267514... not_found
[20/150] checking GB443792431... not_found
[21/150] checking GB770787196... not_found
[22/150] checking GB635075444... not_found
[23/150] checking GB926170571... not_found
[24/150] checking GB606722943... not_found
[25/150] checking GB116694261... not_found
[26/150] checking GB382349968... unknown
[27/150] checking GB133868843... unknown
[28/150] checking GB169452380... unknown
[29/150] checking GB466362473... not_found
[30/150] checking GB612086959... unknown
[31/150] checking GB621060733... not_found
[32/150] checking GB351494593... not_found
[33/150] checking GB119793633... not_found
[34/150] checking GB896138185... unknown
[35/150] checking GB274143902... unknown
[36/150] checking GB636620681... unknown
[37/150] checking GB934406725... unknown
[38/150] checking GB544056260... not_found
[39/150] checking GB384278910... not_found
[40/150] checking GB5292****8... valid [redacted person name]
[41/150] checking GB449194713... not_found
[42/150] checking GB353970576... valid UNIQUE FINISHING MANAGEMENT LTD
[43/150] checking GB356728270... unknown
[44/150] checking GB663760265... not_found
[45/150] checking GB239698839... not_found
[46/150] checking GB234260981... unknown
[47/150] checking GB941819549... not_found
[48/150] checking GB980772627... unknown
[49/150] checking GB979005830... not_found
[50/150] checking GB607329348... unknown
[51/150] checking GB232082248... valid DENNINGTON AR LIMITED
[52/150] checking GB152520792... not_found
[53/150] checking GB183960827... not_found
[54/150] checking GB268405389... unknown
[55/150] checking GB106581917... unknown
[56/150] checking GB640251030... not_found
[57/150] checking GB887706609... not_found
[58/150] checking GB928159106... unknown
[59/150] checking GB192186001... unknown
[60/150] checking GB570719823... unknown
[61/150] checking GB492411690... unknown
[62/150] checking GB265344791... unknown
[63/150] checking GB839844280... unknown
[64/150] checking GB851748602... unknown
[65/150] checking GB500707392... unknown
[66/150] checking GB256421805... unknown
[67/150] checking GB271034491... not_found
[68/150] checking GB543843771... unknown
[69/150] checking GB032676673... unknown
[70/150] checking GB608980749... unknown
[71/150] checking GB401734489... unknown
[72/150] checking GB404115507... unknown
[73/150] checking GB143702730... unknown
[74/150] checking GB116119402... unknown
[75/150] checking GB215405247... unknown
[76/150] checking GB922417443... unknown
[77/150] checking GB444691377... unknown
[78/150] checking GB355338544... unknown
[79/150] checking GB522973284... unknown
[80/150] checking GB626495753... unknown
[81/150] checking GB868348223... unknown
[82/150] checking GB203011448... unknown
[83/150] checking GB376979670... unknown
[84/150] checking GB567213537... unknown
[85/150] checking GB987018387... unknown
[86/150] checking GB987238761... unknown
[87/150] checking GB012064336... unknown
[88/150] checking GB098773892... unknown
[89/150] checking GB113079009... unknown
[90/150] checking GB554367133... unknown
[91/150] checking GB862610924... unknown
[92/150] checking GB467207481... unknown
[93/150] checking GB359429810... unknown
[94/150] checking GB958051450... unknown
[95/150] checking GB407681881... unknown
[96/150] checking GB682933306... unknown
[97/150] checking GB158252557... unknown
[98/150] checking GB723183984... unknown
[99/150] checking GB710647107... unknown
[100/150] checking GB783537495... unknown
[101/150] checking GB165117868... unknown
[102/150] checking GB675486529... unknown
[103/150] checking GB183323178... unknown
[104/150] checking GB321434988... unknown
[105/150] checking GB899738277... unknown
[106/150] checking GB235186996... unknown
[107/150] checking GB307841993... unknown
[108/150] checking GB776161217... unknown
[109/150] checking GB126474903... unknown
[110/150] checking GB923292724... unknown
[111/150] checking GB084873233... unknown
[112/150] checking GB156469044... unknown
[113/150] checking GB279023884... unknown
[114/150] checking GB814770764... unknown
[115/150] checking GB358608565... unknown
[116/150] checking GB098373913... unknown
[117/150] checking GB635811440... unknown
[118/150] checking GB655019190... not_found
[119/150] checking GB763377448... not_found
[120/150] checking GB709688824... unknown
[121/150] checking GB259706036... unknown
[122/150] checking GB497793270... unknown
[123/150] checking GB098118736... not_found
[124/150] checking GB526141668... unknown
[125/150] checking GB843643029... unknown
[126/150] checking GB095428147... unknown
[127/150] checking GB311762680... unknown
[128/150] checking GB998303378... unknown
[129/150] checking GB394606763... unknown
[130/150] checking GB201136432... unknown
[131/150] checking GB971265116... unknown
[132/150] checking GB137545404... unknown
[133/150] checking GB979239795... not_found
[134/150] checking GB437492331... unknown
[135/150] checking GB527113178... unknown
[136/150] checking GB445627381... unknown
[137/150] checking GB219577477... unknown
[138/150] checking GB767095633... unknown
[139/150] checking GB121707209... unknown
[140/150] checking GB768875650... unknown
[141/150] checking GB122911109... unknown
[142/150] checking GB848733726... not_found
[143/150] checking GB222225358... unknown
[144/150] checking GB115412708... unknown
[145/150] checking GB619963637... unknown
[146/150] checking GB2646****3... valid [redacted person name]
[147/150] checking GB911368676... unknown
[148/150] checking GB887415384... not_found
[149/150] checking GB930468369... unknown
[150/150] checking GB173789417... not_found
```

Seems to almost work this way, but the unknown results in the 150-number run were most likely HMRC rate-limiting (HTTP 429). We have 51 real answears from HMRC, 5 were valid (~10%), and thats to be expected because we know we should have 2.2mil  VAT registrations out of the total of 20 mill codes.  Noting that we sometimes receive sole traders, which we have to discard, otherwise we would have a GDPR problem.

Rechecking 5 of them later, all returned normal 'not found' answers. So there is a session limit in the web HMRC.

I later checked this again with 1 request per minute to see if the problem is the speed of the requests or the amount of requests per session and this number seems to be 25-30 lookups per session.

Unlike the public web checker, the API documentation only mentions a per-second limit of 3 requests ( 3/s). If the API also has an unpublished daily limit can only be confirmed with production access, but with my evidence being [OpenCorporates](https://knowledge.opencorporates.com/knowledge-base/gb-vat-code/), I tend to believe an agreement with HMRC is possible. 

Assuming it is possible, with 3 look ups per second we have 259,200 lookups/ day. With 20 million possible codes, we could search for all of them in ~77 days. These calculation are done with the standard rate but the [HMRC also mentions raising the limit](https://developer.service.hmrc.gov.uk/api-documentation/docs/reference-guide#rate-limiting), so assuming a double rate, this could be done in ~40 days.

Other idea: search web for vat

For the search engine i wanted to use Google but apparently it has closed it’s API, so i found Diffbot that got enough free queries.

I will be taking a random sample from the public Companies House csv, only live companies. So i will take like the same amount from all groups micro, small, medium/large, new, subsidiary, dormant. Dormant companies will be used as a control group, because they shouldn't have a vat, so they will be our false positives. Even tough I will take equal amounts of every size group of businees, probably in UK there will more of a few types (Indeed web says micro are biggest group)

I took a 20 companies companies from the pool, all groups mixed. I would have taken more but this aprouch is HMRC heavy and got to check only 6  companies before I got an error.

The query will search for <<"company name" VAT>>, open top results, go trough any relevant page that has chances to list their VAT and search for and regex for GB + 9 digits and check the checksum. Pages that contains company number, postcode or the name should be more probable to have their real vat so keeping that into account

I wanted to verify the results with HMRC API, but since my application for developer credentials are not coming any time soon i decided to automate some checking with selenium.

I built a prototype code with claude to test this idea and after a few tests and a few 429 (Too Many Requests) from the hmrc website. I made it so for each company i check up to 15 candidates until HMRC returns the company name im searching, so not just if its valid.

So i got my first result

```cpp
[1/8] B & D MORRIS ENGINEERING LIMITED: 1 candidate(s), checking up to 1
  starting Chrome...
    [1/1] want: B & D MORRIS ENGINEERING LIMITED         | GB565796874 [hmrc] valid: D & H ENGINEERING LTD
[2/8] ASEPTICORE CONSULTANTS LIMITED: 22 candidate(s), checking up to 15
    [1/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB783177304 [hmrc] valid: A & S CONSULTANTS LIMITED
    [2/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB998852042 [cache] valid: SPHERE IT CONSULTANTS LTD
    [3/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB993625967 [hmrc] valid: AD CONSULTING (LDN) LIMITED
    [4/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB947730494 [hmrc] valid: ACCESS COMMERCIALS (UK) LIMITED
    [5/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB128341917 [cache] valid: ADAMS MEDIA WORK LTD
    [6/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB867798538 [cache] valid: ADAMS REMOVALS LTD
    [7/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB713951045 [cache] valid: ADVICORP PUBLIC LIMITED COMPANY
    [8/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB541178455 [cache] valid: AIRORESERVE LTD
    [9/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB505926053 [cache] valid: ALI SANEI ARCHITECTS LTD
    [10/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB718416433 [cache] valid: ALLEGRO BLINDS LTD
    [11/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB685549677 [cache] valid: ANDREW FELL LIMITED
    [12/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB675697371 [hmrc] valid: ARDENT SECURITY LTD
    [13/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB108185031 [cache] valid: ABBEY STEVENS LTD
    [14/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB980754194 [cache] valid: CES INVESTMENTS LTD
    [15/15] want: ASEPTICORE CONSULTANTS LIMITED           | GB226086121 [hmrc] valid: FORWARD THINKER DEVELOPMENTS LTD
[3/8] LANDSAND LTD: 33 candidate(s), checking up to 15
    [1/15] want: LANDSAND LTD                             | GB404636709 [hmrc] not_found: -
    [2/15] want: LANDSAND LTD                             | GB844815411 [hmrc] valid: ANTHONY & SONS LTD
    [3/15] want: LANDSAND LTD                             | GB321601510 [hmrc] valid: APM ENGINEERING LIMITED
    [4/15] want: LANDSAND LTD                             | GB205554820 [cache] valid: BURRFIELDS CAR SALES LIMITED
    [5/15] want: LANDSAND LTD                             | GB782619107 [cache] not_found: -
    [6/15] want: LANDSAND LTD                             | GB138270808 [hmrc] valid: DEFY TRAINING LTD
    [7/15] want: LANDSAND LTD                             | GB918899551 [cache] valid: EO PROPERTIES LTD
    [8/15] want: LANDSAND LTD                             | GB864943385 [cache] valid: GIBBS PRECISION ENGINEERING LTD
    [9/15] want: LANDSAND LTD                             | GB884280595 [cache] valid: GRL BUILDING SERVICES LIMITED
    [10/15] want: LANDSAND LTD                             | GB562113572 [cache] valid: GUESTBERRY LIMITED
    [11/15] want: LANDSAND LTD                             | GB906858393 [hmrc] valid: LMK VEHICLE SERVICE CENTRE LIMITED
    [12/15] want: LANDSAND LTD                             | GB918196889 [hmrc] valid: TEESSIDE LGV TRAINING LIMITED
    [13/15] want: LANDSAND LTD                             | GB389306853 [hmrc] valid: TAYLOR WATMORE LIMITED
    [14/15] want: LANDSAND LTD                             | GB295483654 [cache] valid: ADVANCED
    [15/15] want: LANDSAND LTD                             | GB370139316 [cache] not_found: -
[4/8] SCHOOLS INVESTMENT COMPANY (IRL) LIMITED: 1 candidate(s), checking up to 1
    [1/1] want: SCHOOLS INVESTMENT COMPANY (IRL) LIMITED | GB425729482 [hmrc] valid: FITNESS 4 SCHOOLS LIMITED
[5/8] RAIBANK GARDENS MANAGEMENT COMPANY: 13 candidate(s), checking up to 13
    [1/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB140648033 [hmrc] valid: FORMAT MEDIA LIMITED
    [2/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB111406864 [hmrc] valid: MET TRADING LTD
    [3/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB478992663 [hmrc] valid: ALPHARM LTD
    [4/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB808015063 [hmrc] valid: AUM HEALTHCARE LIMITED
    [5/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB176878247 [hmrc] valid: AURORA RESOURCING LTD
    [6/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB691669779 [hmrc] valid: BATH AND DISTRICT PHARMACY LIMITED
    [7/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB825712531 [cache] valid: BHNK LTD.
    [8/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB924488693 [hmrc] valid: BPP PROPERTIES LIMITED
    [9/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB488871672 [hmrc] valid: DEHAL SUPERMARKET LIMITED
    [10/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB559679175 [hmrc] valid: DHILLON ACCOUNTANTS LIMITED
    [11/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB854530622 [cache] valid: FORWARD VENTURES LIMITED
    [12/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB677300922 [hmrc] valid: GREENCROSS PHARMACY LTD
    [13/13] want: RAIBANK GARDENS MANAGEMENT COMPANY       | GB224987476 [hmrc] valid: KRISMO LINE LTD
[6/8] EAST MIDLANDS HOLDINGS LIMITED: 34 candidate(s), checking up to 15
    [1/15] want: EAST MIDLANDS HOLDINGS LIMITED           | GB838706987 [hmrc] valid: ALPINE (EAST MIDLANDS) LIMITED
    [2/15] want: EAST MIDLANDS HOLDINGS LIMITED           | GB690042061 [hmrc] valid: SHREDALL (EAST MIDLANDS) LTD
    [3/15] want: EAST MIDLANDS HOLDINGS LIMITED           | GB302081754 [cache] valid: MIDLAND PROPERTY AND BUILDING SERVICES LIMITED
    [4/15] want: EAST MIDLANDS HOLDINGS LIMITED           | GB228600815 [hmrc] valid: REG CIVIL ENGINEERS LTD
    [5/15] want: EAST MIDLANDS HOLDINGS LIMITED           | GB346979440 [hmrc] valid: PAAL HOLDINGS LIMITED

  HMRC returned HTTP 429 (Too Many Requests). Stopping the run; answers so far are saved. Wait before running again.
```

Now that I think about it, it may be wiser to check more companies and less vat codes, i have to check this later, but for now i have a 429 and from what ive seen it last a few hours. 

For now lets analyze the results:  we got 50 vat number out of which 47 were valid so 94% valid but 0 correct. But 0 out 6 belonged to the right company. The wrong matches share words with the target like for example  ASEPTICORE <u>CONSULTANTS LIMITED</u>  and A & S <u>CONSULTANTS LIMITED</u>  or B & D MORRIS *ENGINEERING LIMITED*  and  D & H <u>ENGINEERING LTD</u>. Also LANDSAND LTD should be dormant and thus not a have a vat but the search query 33 candidates which is a lot of noise. So a more loose matching would certainly produce a lot of false positives due to noise 

Third idea: find companies websites. The last results(searching for company+ vat) returned a lot of pages with lists of VATs which were useless so I want to aim for the companie’s website with an about page or legal page.

Search “company name” + postcode

Skip directories, Companies House copies etc. like before and try domain guessing

Check if the site contains company number or postcode to be genuine

Look for VAT on these sites.

I tried searching for 100 companies (only from 4 groups: micro, small, medium/large, subsidiary, i can take a larger number because i will probably get less codes to check on HMRC than last time. Out of which i found 25 websites ( 8 by company number and 17 by postcode). I found 6 codes, 5 were correct and matched the company name  and 1 matched to the parent company, to be noted that the 5 correct were taken as confirmed by the company number while the other wrong match was taken by postal code.

The conclusion seems to be that it works for a very small amount of companies about 5 out 100 but its precise with 5/6 VAT numbers were the correct codes. The only good thing about it is that is a cheap query.

I reran this test with a bigger pool: 1001 companies, 143 from each of the 7 groups. I found a website for 202 companies (~20%) and 32 candidate VAT numbers for 30 companies (~3%). I checked the 32 numbers with HMRC and of which 28 were valid. Comparing the name and postcode with Companies House. 8 companies matched on both, 5 on name only, 8 on postcode only, 7 were a different company and 2 were not registered.  So that brings our total of 13 right vat codes and 17 wrong.  From the 17 wrong ones are 6 same group companies and 9 unrelated or share the same address and 2 not registered. Now the small run precision can be adjusted from 5/6 to 13/30.

The original sites_1000.csv was overwritten by accident during a test run, so I reran the website search (sites_1000b.csv, found_vrns_sites_1000b.csv). It confirmed 204 sites (202 originally) and gave 31 of the same 32 candidate numbers. The one difference: the rerun missed Pentraeth Automotive, which HMRC had confirmed, and found a new number for Bridgemere Charterhall, which I did not check at HMRC, so I don't count it.

I didn't use Common Crawl for searching as downloading live doesn't seem to be an issue, at least for my small testing amount. Of course scaling up would benefit any optimization.

A law from Electronic Commerce Regulations 2002 ([https://www.legislation.gov.uk/uksi/2002/2013/regulation/6](https://www.legislation.gov.uk/uksi/2002/2013/regulation/6)) says that every VAT-registered businesses that provide an online service must provide their VAT code on their website. So online shops, e-commerce, software services and other larger companies should have the highest accuracy for finding their VAT. This would be useful for any clients that work with these types of businesses.

I found also that the customs EORI number contains the VAT number. For a VAT registered business the frist 9 digits of the EORI code correspond to the VAT code and three additional zeros( + 000) at the end. I didnt test it, but expect it to be second place to find the codes, but only for business that import or export goods which is at most ~17% of the total of 2.2 mill registered VAT businesses. 

I also had AI check public records, most of them only gave Companies House number but none showed the VAT number. Therefore I believe public records are a dead end for VAT numbers.

4th idea: Peppol Directory e-invoicing network

I found out that they hold a public record of every registered company on Peppol. For UK, the Peppol identifier is the VAT number. There are plans to become mandatory from April 2029, so this problem will be solved by then if identifiers stay public.

I downloaded the full directory and found 22,918 UK companies, which compared to 2.2mil VAT registrations, is about 1%.  Not a lot for now but good to consider.

**Part 3: What you’d do with real resources.**

1. For enumerating HMRC, an application with the current API limits can solve the whole database in 3 months. The bigger budget doesn't really help here as the bottleneck are the queries, and proxy infrastructure would only be useful for the web version of HMRC but this would this would be gray area, I’m not sure if its legal, and HMRC could take notice and ban the proxy range. (That being said, 20 million / 25 query session = 800k session, so in 10 days would mean 80k different IPs.) As for the cost the API is free, so this is mostly engineering and I said, at 3 request per second we can achieve the goal in ~77 days
2. For the web scraper, a cluster using Common Crawl i think could speed up the searching and also be the cheapest solution to finding a part of the VAT codes. And for the missing data live crawling would benefit from the big crawling budget and if it’s the case, a proxy infrastructure. An annotation team could help resolve the small percentage of unclear matches, in the cases where the matching cant decide for example: parent companies, vat groups, a trading name etc. As for improving, finding a website may improve, for my example we only found 202/1001, which is a crawler problem, a better solution would improve a lot the percentage of sites found, but finding the VAT on the website, we cant improve on this, a lot companies just don't publish their code and we can’t do anything about it. My numbers (30 VAT code found out of 202 genuine websites) suggest about 15%. As for the cost, the Diffbot api cost is 0.0009$ for Plus rate so for all 4.2 million active companies we have a search only cost of 3 780$.

Debate topic 4: Selling

Out of my examples, I would not be comfortable selling a database built on top of HMRC web checker using selenium and a proxy network. This is the most gray area and this method gets around their limits, and might be illegal or at the very least breach HMRC terms of use.

Ai usage: 

I used Claude to help me write the implementation, look up sources and check some public records. The reasoning, key-decisions, solving ideas are all mine and conclusions are all mine.

**Sources**

Companies House Free Company Data Product (BasicCompanyData)

[https://download.companieshouse.gov.uk/en_output.html](https://download.companieshouse.gov.uk/en_output.html)

OpenCorporates GB VAT codes

[https://knowledge.opencorporates.com/knowledge-base/gb-vat-code/](https://knowledge.opencorporates.com/knowledge-base/gb-vat-code/)

HMRC Check a UK VAT number API

[https://developer.service.hmrc.gov.uk/api-documentation/docs/api/service/vat-registered-companies-api/1.0](https://developer.service.hmrc.gov.uk/api-documentation/docs/api/service/vat-registered-companies-api/1.0)

HMRC API rate limiting (3 requests per second and raising the limit)

[https://developer.service.hmrc.gov.uk/api-documentation/docs/reference-guide#rate-limiting](https://developer.service.hmrc.gov.uk/api-documentation/docs/reference-guide#rate-limiting)

HMRC public web checker (used with Selenium)

[https://www.gov.uk/check-uk-vat-number](https://www.gov.uk/check-uk-vat-number)

Diffbot Web Search API

[https://www.diffbot.com/docs/web-search/](https://www.diffbot.com/docs/web-search/)

Peppol Directory search and participants CSV

[https://directory.peppol.eu/public](https://directory.peppol.eu/public)

Peppol Directory: what it contains

[https://directory.peppol.eu/public/locale-en_US/menuitem-docs-introduction](https://directory.peppol.eu/public/locale-en_US/menuitem-docs-introduction)

UK mandatory e-invoicing from April 2029 (ACCA)

[https://www.accaglobal.com/gb/en/technical-activities/technical-resources-search/2026/October/Mandatory-e-invoicing.html](https://www.accaglobal.com/gb/en/technical-activities/technical-resources-search/2026/October/Mandatory-e-invoicing.html)

EORI /registered businesses

[https://www.gov.uk/government/statistics/customs-importer-and-exporter-population-2025/customs-importer-and-exporter-population-2025](https://www.gov.uk/government/statistics/customs-importer-and-exporter-population-2025/customs-importer-and-exporter-population-2025)

Central Digital Platform factsheet

[https://www.gov.uk/government/publications/procurement-act-2023-short-guides/central-digital-platform-factsheet-html](https://www.gov.uk/government/publications/procurement-act-2023-short-guides/central-digital-platform-factsheet-html)

LGA guidance on publishing spending and procurement information

[https://www2.local.gov.uk/sites/default/files/documents/publishing-spending-and-p-485.pdf](https://www2.local.gov.uk/sites/default/files/documents/publishing-spending-and-p-485.pdf)

Entity identifiers in UK public procurement data (Cosmin Marginean blog)

[https://world.hey.com/cos/entity-identifiers-in-uk-public-procurement-data-5f3f3815](https://world.hey.com/cos/entity-identifiers-in-uk-public-procurement-data-5f3f3815)

Electronic Commerce Regulations 2002 

[https://www.legislation.gov.uk/uksi/2002/2013/regulation/6](https://www.legislation.gov.uk/uksi/2002/2013/regulation/6)

## How to run

### Requirements
- Python 3
- Google Chrome (for the Selenium checker)
- Packages: `pip install pandas requests beautifulsoup4 selenium python-stdnum`
- Environment variable `DIFFBOT_TOKEN` (Diffbot API token)
- The full Companies House CSV (~2.6 GB) is only needed to draw a new sample. To reproduce the results, sample.csv is enough.
### Pipeline

1. **(Optional) Sample.** `sample.csv` is the exact sample used in the results: 1,001 live companies, 143 from each of the 7 groups, seed 2026. To draw a new one:
   ```
   python find_vat.py --companies BasicCompanyDataAsOneFile-2026-11-01.csv --per-group 143 --sample-only
   ```
   This overwrites `sample.csv`, and a different Companies House snapshot gives a different sample.

2. **Find websites and VAT numbers.** One Diffbot search per company. Saves `sites_1000b.csv` and `found_vrns_sites_1000b.csv`.
   ```
   python find_site_vat.py --sample sample.csv --shuffle --tag 1000b
   ```
   The HMRC checks and matches in steps 3 and 4 use the numbers from my first run (`found_vrns_sites_1000.csv`). A rerun gives almost the same numbers (31 of 32).

3. **Check the numbers on the HMRC web checker.** HMRC stops answering after about 25-30 lookups per session, so run this in batches and merge the output files into `checked_1000.csv`.
   ```
   python vat_probe.py --web --input found_vrns_sites_1000.csv --out checked1_1000.csv --delay 4
   ```

4. **Match HMRC's name and postcode against Companies House.** Prints a summary per group and saves `matches_1000.csv`.
   ```
   python match.py --found found_vrns_sites_1000.csv --checked checked_1000.csv --out matches_1000.csv
   ```

### Earlier experiments
- Brute-force probe (random checksum-valid numbers): `python vat_probe.py --web -n 150 --delay 4`
- Search with "VAT" and check up to 15 candidates per company: `python find_vat.py --sample sample.csv`, then `python verify_until_match.py`

### Output files
- `sample.csv`: the sampled companies
- `sites_1000b.csv`: website candidates per company
- `found_vrns_sites_1000.csv`: VAT numbers found on websites
- `checked_1000.csv`: HMRC results
- `matches_1000.csv`: final verdict per company