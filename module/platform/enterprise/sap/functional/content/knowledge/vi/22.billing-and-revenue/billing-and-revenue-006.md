# Chẩn đoán hóa đơn chưa tạo accounting document hoặc bị chặn ghi nhận

Billing document đã có số nhưng không thấy accounting document là một hiện tượng, chưa phải root cause. Chứng từ có thể không relevant cho FI, được giữ để kiểm tra trước khi release, gặp lỗi account determination hoặc đã post nhưng người dùng đang tìm sai company/year hoặc xem trạng thái cũ.

Bài hướng dẫn chẩn đoán từ **business purpose, trạng thái billing và log của exact document** đến accounting entries thực tế. Trong SAP Functional, kết quả cần nối dữ liệu chủ, chứng từ và bút toán giữa Sales, Inventory, Tax và Finance; không chỉ làm một cột status chuyển màu xanh.

## 1. Mục tiêu và phạm vi

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt billing chưa tạo, billing đã tạo chưa FI và FI đã có nhưng chưa tìm thấy.
2. Xác minh billing type có relevant cho accounting hay không.
3. Tách intentional posting hold, manual release và posting errors.
4. Đọc business status, accounting transfer/posting status và error logs đúng context.
5. Phân tích payer/material account-assignment groups, account keys và revenue determination.
6. Chẩn đoán pricing, tax, payer/company-code data, period và account-assignment constraints.
7. Sửa đúng origin rồi release lại existing billing document bằng supported process.
8. Tránh tạo invoice, journal hoặc retry events trùng để “bù” missing accounting.
9. Đối chiếu customer, revenue, discounts, tax và logistics effects sau release.
10. Bàn giao expected/actual, root cause, residual blockers và evidence có thể kiểm tra lại.

### 1.2. Mô hình chính

Main dùng SAP S/4HANA Sales Billing tích hợp FI Accounts Receivable trong cùng hệ thống. Outbound delivery đã GI, invoice regular relevant cho FI, không có payment, intercompany, external tax engine hoặc Central Finance replication.

Các branches Cloud Public Edition, Private Edition/on-premise, invoice list, payment-card authorization, external posting và revenue accounting phải được chốt riêng. Không ghép mọi architecture thành một quy trình transaction code.

Không có PRACTICE_CONTEXT riêng được cung cấp. **BR226** và các clones là dữ liệu học tập tự chứa, không phải tenant results hoặc dữ kiện từ bài khác.

### 1.3. Chốt scope trước khi diagnosis

~~~text
Product/deployment/release:
Company/sales area/chart of accounts/currency:
Billing/reference types và purpose:
Accounting relevance và transfer architecture:
Automatic posting/manual release/approval setup:
Actual billing status/transfer status field và code list:
Source order/delivery/GI references:
Payer/customer company-code data:
Customer/material account-assignment groups:
Pricing procedure/account keys/relevant conditions:
Account-determination procedure/access/mappings:
Tax code/account data:
Posting date/period/currency/account assignments:
Output/eDocument/payment/clearing state:
App/API/job và executor roles:
Integration/replication/messages nếu có:
Cutoff và expected accounting outcome:
~~~

Thiếu read access hoặc configuration context là blocker cho kết luận phụ thuộc, không là bằng chứng chưa có FI posting.

### 1.4. “Bị chặn ghi nhận” cần định nghĩa

Trong bài, “ghi nhận” chủ yếu là **post billing data sang FI để tạo journal entry**. Nó khác:

- Source bị billing block nên chưa tạo invoice.
- Output/eDocument chưa gửi hoặc chưa được chấp nhận.
- Payment chưa nhận hoặc chưa cleared.
- Recognized revenue trong deferred/event-based/revenue-accounting process.
- Central Finance target chưa nhận replication dù source FI đã post.

Nếu user nói “chưa ghi nhận doanh thu”, phải xác định họ đang hỏi layer nào trước khi release hoặc correction.

## 2. Mô hình trạng thái để tránh chẩn đoán sai

### 2.1. Chuỗi chính

~~~text
Order/delivery đủ điều kiện
  → billing saved
    → relevant cho FI?
      → giữ để kiểm tra/manual release hoặc automatic attempt
        → accounting validation/determination
          → journal entry created
            → output/payment/revenue processes theo scope.
~~~

Billing creation và FI posting có thể được gọi liên tiếp trong một app, nhưng vẫn có identities/statuses riêng. Một error ở bước sau không tự xóa billing đã save.

### 2.2. Bảng phân loại đầu tiên

| Quan sát | Khả năng | Cần xác minh trước action |
|---|---|---|
| Không có billing ID thật |Source/proposal chưa tạo thành document |Creation log và source flow |
| Có pro forma, không FI |Có thể đúng design |Billing type/purpose/relevance |
| Có invoice, To be posted |Manual setting/hold hoặc error |Actual status details và log |
| Có incomplete invoice |Missing required data/pricing |Incompletion và supported correction |
| Có journal nhưng flow hiển thị khác |Selection/link/status inconsistency |Target FI keys/reference và live status |
| Source FI có, Central Finance target chưa có |Replication issue |Source/target architecture và messages |
| Invoice canceled trước FI |Có thể không cần journal cho cặp cancellation |Original/cancellation state |
| Không thấy AR open item |Chưa FI, wrong filters, clearing hoặc special process |Journal/customer items và clearing |

Không mặc định “không thấy open item” nghĩa “chưa có accounting document”. Một receivable đã cleared không còn trong open-items-only view.

### 2.3. Business status và technical transfer fields

SAP billing apps có lifecycle statuses như To be posted, Incomplete, Completed và Canceled. Completed thường gắn posting thành công nhưng cũng có exceptions như documents không relevant FI hoặc invoice-list/IDoc scenarios. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?advAll=Returns+and+CBAR+Process+&locale=en-US).

Vì vậy, không dùng một status text làm proof cho mọi accounting outcome. Đọc type/relevance và target journal entries phù hợp.

### 2.4. Ví dụ code list của một API

Một SAP Billing Document Header API có field AccountingTransferStatus với examples:

| Value trong field đó | Business meaning được tài liệu mô tả |
|---|---|
| Blank |Error in accounting interface |
| A |Blocked from forwarding to FI |
| B |Journal entry chưa tạo do account determination |
| C |Journal entry đã tạo |
| D |Không relevant accounting |
| E |Billing canceled |
| F |Pricing error |
| K |Authorization-related failure theo field context |

Đây là examples cho **đúng field/API**, không là bảng codes universal cho mọi app/ERP release. Field AccountingPostingStatus, lifecycle status và InvoiceClearingStatus có nghĩa riêng; không hoán đổi. [Billing Document Header — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html).

Trong log thực hành, ghi field name, value, label, product/release và timestamp. Không chỉ ghi “status B” thiếu context.

### 2.5. Authorization cũng cần phân loại

“Authorization error” có thể là quyền user/role cho action hoặc authorization của electronic payment theo specific status/job category.

Không gán mọi chữ authorization cho thiếu role FI. Đọc exact message/object/process và chuyển đúng owner. Không xin quyền rộng chỉ vì một category summary có chữ đó.

## 3. Case BR226: invoice đã có nhưng thiếu account cho discount

### 3.1. Dữ kiện

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales area/chart |C226 / S226-D20-V20 / COA226 |
| Payer/sold-to/ship-to |PY226 / ST226 / SH226 |
| Material/plant/storage location |MAT226 / P226 / L226 |
| Order/item |SO226/item10,6 EA |
| Delivery |D226A 6 EA, GI completed |
| Opening unrestricted stock |20 EA |
| Cost cố định fixture |250.000 VND/EA |
| Base selling price |400.000 VND/EA |
| Trade discount |5% của base value |
| Tax giả lập |10% của net after discount |
| Billing target |INV226A, regular invoice relevant FI |
| Billing currency |VND, same FI currency trong main |
| Posting date/period |2027-02-10, kỳ mở trong fixture |
| Payment/returns/cancellation |Không có |
| Automatic FI posting |Được bật; attempt ban đầu fail |
| Customer/material account-assignment groups |CAG226 / MAG226, đã có đúng trong billing |
| Revenue account key |REV226, mapping hợp lệ |
| Sales-deduction account key |DED226, thiếu mapping cho combination của fixture |
| Tax/customer account data |Đủ và hợp lệ trong main |
| Other validation failures |Không có trong main |

Các keys/account labels là aliases học tập; dùng actual chart/accounts/configuration hợp lệ trong lab. Tax 10% chỉ phục vụ số học, không là khuyến nghị thuế cho giao dịch thật.

### 3.2. Expected commercial amounts

~~~text
Base 6×400.000=2.400.000.
Discount 5%×2.400.000=120.000.
Net 2.280.000.
Tax 10%×2.280.000=228.000.
Gross/customer receivable2.508.000.
~~~

Discount active và posting-relevant theo configuration của fixture. Net value đúng chưa bảo đảm account cho cả revenue và deduction đều tìm được.

### 3.3. Logistics đã post trước invoice

~~~text
GI 6.
Stock 20−6=14 EA.
Inventory value opening20×250.000=5.000.000.
GI cost 1.500.000.
Closing inventory value 3.500.000.
~~~

GI đã có material/accounting documents của riêng logistics. Không dùng những documents này làm proof invoice revenue/AR đã post.

Accounting failure của invoice không tự reverse GI hoặc đưa stock về20.

### 3.4. Expected invoice journal sau recovery

Theo account layout của fixture:

| Direction | Account meaning | Amount VND |
|---|---|---:|
| Debit |Customer AR của PY226 |2.508.000 |
| Debit |Sales deductions theo DED226 |120.000 |
| Credit |Gross sales revenue theo REV226 |2.400.000 |
| Credit |Output tax payable |228.000 |

~~~text
Total debit 2.628.000 = total credit 2.628.000.
Net revenue 2.400.000−120.000=2.280.000.
~~~

Actual tenant có thể net discounts vào revenue hoặc khác line representation theo account keys. Main cố ý tách deduction account để làm rõ missing mapping; không hardcode universal journal layout.

### 3.5. Checkpoints

| Mốc | Event | Billing/FI expectation | Stock |
|---|---|---|---:|
| A0 |GI 6 đã xong, chưa invoice |No invoice AR/revenue effect |14 |
| A1 |INV226A saved; auto posting fail |Billing 6/gross 2.508.000 tồn tại; chưa invoice journal theo verified fixture |14 |
| A2 |Đọc status/log/analysis |Xác nhận missing DED226 mapping, không phải thiếu CAG/MAG |14 |
| A3 |Owner sửa mapping được giao |Determination tìm đúng accounts; chưa mặc định journal đã có |14 |
| A4 |Release existing INV226A |Một journal chain hợp lệ, posted status/readback |14 |
| A5 |Reconcile/output theo scope |AR 2.508.000, net revenue 2.280.000, tax 228.000 |14 |

A3 sửa configuration chưa tự nghĩa mọi blocked invoices được posted. A4 cần action/reprocessing và target evidence.

### 3.6. Quantity trước/sau FI release

INV226A6 đã tồn tại ở A1. Source regular billing state có thể đã ghi billed6 dù FI chưa post.

~~~text
Order6 → delivery/GI 6 → billing 6.
A1:billing amount có, invoice accounting chưa có.
A4:billing amount vẫn6/gross 2.508.000; FI effect được tạo.
~~~

Không tạo invoice 6 mới để “lấy accounting”. Nếu tạo duplicate ngoài supported source checks, customer entitlement có thể bị ghi hai lần.

### 3.7. Main khác intentional hold

Main automatic posting attempted và fail do mapping. Clone MANUAL226 sẽ tắt automatic posting có chủ ý, data/determination đều đúng.

Hai ca cùng có thể xuất hiện trong worklist To be posted nhưng root causes/owners khác nhau. Đừng gộp chúng thành “SAP tự lỗi không post”.

## 4. Quy trình diagnosis sáu bước

### 4.1. Xác minh object và expected FI relevance

1. Exact billing ID/type/category và source references.
2. Document là regular invoice, pro forma, preliminary, invoice list hay cancellation?
3. FI phải được tạo trong system nào và bằng process nào?
4. Có journal indirect/grouped theo architecture không?
5. Expected amounts/company/currency và business owner là ai?

Nếu purpose non-FI, không release cưỡng ép. Nếu expected không rõ, có thể hoàn thành evidence read trước khi quyết định mutation.

### 4.2. Chụp current state

Ghi live billing status/transfer fields, errors, dates, accounting references, output/payment state và automation đang chạy.

Không chỉ dùng ảnh hôm qua hoặc dashboard cached. Đọc actual document tại cutoff hiện tại.

### 4.3. Tra target posting trước retry

Tìm qua supported navigation/source reference và FI selectors:

~~~text
Company code/document number/fiscal year:
Billing reference/source business transaction:
Payer/customer:
Posting date range và currency:
All items hay open-only:
Reversal/clearing và relevant ledger view:
System nguồn/target:
~~~

Nếu không có quyền, ghi UNKNOWN/BLOCKED cho target existence. Không biến “không tìm thấy do filter/quyền” thành “chưa post”.

### 4.4. Đọc log của exact attempt

Giữ message class/number/text nếu app cung cấp, timestamp, billing/item, account/tax/field liên quan và job/request ID.

Một summary category “accounting interface” chưa đủ root cause. Đọc detail line; fix có thể thuộc period, tax, master hoặc derivation.

### 4.5. Sửa origin và reprocess existing document

Phân loại data/config/intentional hold/technical/status issue; chuyển đúng owner và dùng supported update/release process.

Không sửa status fields trực tiếp. Không tạo manual FI journal để bypass billing bridge khi chưa có correction design.

### 4.6. Readback và đóng loop

Kiểm posted status, exact journal references, amounts/accounts/assignments, source quantities, stock không bị thay bởi FI release, output và remaining blockers.

Một success toast không đủ. A4 phải đọc target journal và reconcile bridge, không chỉ status C.

## 5. Chưa relevant FI, chưa release và lỗi là ba nhóm khác nhau

### 5.1. Pro forma hoặc non-FI documents

Pro forma có thể có amount/output nhưng không tạo customer AR/revenue journal của regular invoice. Billing type/purpose quyết định expected accounting relevance.

Clone PRO226 có6 EA pro forma, amount minh họa giống main. Không có invoice journal là expected nếu type/process đúng. Không đổi nó sang FI-relevant chỉ để mọi document có accounting number.

Non-FI không có nghĩa không cần audit/output lifecycle. Giữ source, version và business purpose; tách khỏi backlog invoices phải post.

### 5.2. Preliminary khác saved billing

Preliminary billing document hoặc simulation không phải final billing invoice. Người dùng có thể nhìn preview/number của object trung gian và tìm accounting document không tồn tại theo design.

Tra object category và creation flow. Không dùng preliminary amount để báo posted revenue. Nếu final billing đã tạo từ preliminary, lấy exact final ID và settings của app đã tạo nó.

### 5.3. Automatic posting chưa bật

SAP nêu Create Billing Documents có setting automatic posting; khi tắt, billing có thể được tạo mà chưa có accounting document. Đây có thể là intended behavior. [KBA 2622783 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/2622783).

Clone MANUAL226:

~~~text
Billing saved 6, gross 2.508.000.
Automatic posting off theo lab design.
Data/account determination hợp lệ.
No failed-posting error được xác nhận.
Action tiếp theo:authorized manual release existing invoice.
~~~

Không gọi missing mapping khi chưa có analysis/log. Bật setting cho documents tương lai cũng chưa tự chứng minh invoice cũ đã posted.

### 5.4. Posting hold theo billing type/document

Một hold có thể yêu cầu review trước FI. Kiểm type/document controls và workflow/release requirement của tenant.

Nếu business muốn giữ, pending state đúng design nhưng cần owner/SLA. Nếu đã đủ điều kiện release, dùng action được hỗ trợ và readback.

Không bỏ hold toàn billing type để xử lý một invoice khi scope chỉ cho một document. Đừng coi intentional control là lỗi cần disable.

### 5.5. Billing block trên source khác accounting posting block

| Loại block/state | Giai đoạn | Câu hỏi |
|---|---|---|
| Source billing block |Trước hoặc khi billing creation theo scenario |Item có được tạo invoice không? |
| Billing incomplete |Billing đã có nhưng data chưa đủ |Required data nào thiếu? |
| Accounting/posting hold |Billing đã có |Có được chuyển FI lúc này không? |
| FI posting error |Attempt đã fail |Exact validation/determination nào fail? |
| Output error |Invoice/FI có thể đã xong |Thông điệp gửi/in có thành công không? |
| Payment block/clearing |Sau customer item theo process |Settlement bị giữ/chưa allocated vì sao? |

Không xóa source block để sửa account determination của invoice đã có. Không đổi payment terms để vượt period error.

### 5.6. Cancellation trước FI

Nếu original billing chưa posted và đã canceled đúng process, có scenario cả original/cancellation không cần tạo journal entries; status canceled không phải backlog cần release. [Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html).

Tra original/cancellation references và exact state. Không force post canceled invoice vì thấy amount 2.508.000 chưa có FI.

### 5.7. Đã post qua group/special route

Invoice-list, IDoc hoặc specialized posting có thể thay cách accounting references/status hiển thị. Phải đọc architecture và supported navigation.

Không yêu cầu một journal riêng giống main nếu process hợp lệ dùng grouping khác. Cũng không xem status Completed là proof target exists khi type non-FI.

## 6. Account determination: đọc effective data và analysis

### 6.1. Ba nhóm nguyên nhân

SAP nêu errors có thể do thiếu account-assignment group của payer/material hoặc configuration account determination không phù hợp; có thể đọc groups và chạy revenue-account analysis trên billing document. [Analyzing Errors in Account Determination — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/a570b6535fe6b74ce10000000a174cb4.html?form=MG0AV3).

Main CAG226/MAG226 đã có, nên không sửa master groups chỉ vì category error là account determination. Analysis phải chỉ ra combination/account key thiếu DED226.

### 6.2. Các inputs cần giữ

~~~text
Company/chart of accounts:
Sales organization:
Billing type/account-determination procedure:
Payer/customer account-assignment group:
Material/product account-assignment group:
Pricing procedure/condition/account key:
Access/condition-table keys:
Effective record/mapping:
Determined G/L account:
G/L existence/company-code readiness:
Account assignment/currency/tax constraints:
~~~

Exact keys/accesses phụ thuộc procedure. Không khẳng định mọi determination always dùng đủ tất cả fields trên một access.

### 6.3. Account key từ pricing

Pricing condition có business amount đúng nhưng posting account key/rule có thể khác. Gross sales, sales deduction và freight có thể tìm accounts riêng.

Main:

| Condition meaning | Value | Key | Mapping |
|---|---:|---|---|
| Base price |2.400.000 |REV226 |Có |
| Discount |−120.000 |DED226 |Thiếu combination |
| Output tax |228.000 |Tax determination/FI tax setup |Hợp lệ trong fixture |

Không chỉ test price/revenue account rồi nói invoice accounts đầy đủ. Discount posting cũng có thể làm toàn posting attempt fail.

### 6.4. Không nhầm material valuation class

Material account-assignment group dùng cho SD revenue determination khác valuation class của inventory account determination.

GI đã post thành công với inventory/COGS accounts không chứng minh revenue/deduction accounts của invoice đúng. Ngược lại, sửa SD revenue mapping không tự thay inventory accounts.

Main GI 1.500.000 có journal riêng, invoice net 2.280.000 có path riêng.

### 6.5. Data trong billing mới là input của attempt

Current payer/material master có groups đúng nhưng billing cũ có thể giữ values cũ. Đọc actual header/item accounting data trên invoice.

Nếu cần update existing billing data, dùng supported fields/actions và owner trong product; master save không được giả định retroactive.

Clone MASTER226:

~~~text
Master hiện cóCAG226.
Billing actual customer group blank.
~~~

Root distinction là source/document data chưa đúng, không phải configuration mapping thiếu nếu access key khác main.

### 6.6. Analysis theo từng access

Ghi:

1. Procedure/condition type đang xử lý.
2. Account key và item context.
3. Accesses được thử hoặc skipped.
4. Effective keys.
5. Record tìm được/không tìm được.
6. Account trả về và reason nếu invalid.
7. Expected mapping được FI owner xác nhận.

Không chụp mỗi dòng “no account found” mà bỏ keys. Cũng không thêm general fallback account để tất cả invoices post khi business cần segmentation chính xác.

### 6.7. Main correction A3

Owner configuration được giao:

~~~text
Xác nhận missing record cho COA226/S226/CAG226/MAG226/DED226
theo actual access của fixture.
Assign expected sales-deduction G/L account đã được FI chuẩn bị.
Không đổiREV226 hoặc tax mapping không liên quan.
Readback mapping và simulation/determination result.
~~~

Các fields chỉ là expected combination minh họa; actual table/access của tenant quyết định key set. Không tạo account numbers mới tùy ý.

Sau fix, invoice chưa tự có journal cho tới khi release/reprocess thành công.

### 6.8. Tax accounts khác revenue determination

SAP Learning phân biệt VAT account assignment nằm trong FI tax settings, không phải mọi tax account được tìm bằng SD revenue condition technique. [Setting Up Account Determination — SAP Learning](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b).

Nếu message yêu cầu valid tax code/account, chuyển tax/FI context; không chỉ thêm revenue account record. Main tax setup đúng để cô lập DED226.

### 6.9. Reconciliation account

Payer customer line dùng reconciliation account/default hoặc determination theo configuration. Revenue G/L đúng chưa chứng minh customer company-code data/reconciliation mapping đúng.

Nếu tenant dùng alternative reconciliation account, ghi expected rule và target account; không tự fail chỉ vì khác payer-master default. Nếu mapping sai thật, sửa correct process/owner.

### 6.10. Mapping rộng có thể che sai dữ liệu

Một general fallback có thể làm blank group post vào tài khoản không phù hợp. Success technical không thay semantic check.

Acceptance cần expected accounts/assignments và business classification, không chỉ one journal created. Đừng sửa master groups hàng loạt để “tất cả dùng cùng account” khi owner chưa chốt requirement.

## 7. Pricing, incompletion và thuế

### 7.1. Pricing error

Các hướng kiểm:

- Mandatory price/condition thiếu hoặc invalid.
- Active/inactive/statistical status bị hiểu sai.
- Quantity/UoM/pricing unit/currency conversion.
- Pricing procedure/requirements/formulas.
- Manual condition, scales và copy/repricing behavior.
- Net/tax/gross inconsistencies theo supported validation.

Không tạo manual FI amount để invoice incomplete vẫn có revenue. Sửa pricing/document data bằng supported process rồi đọc lại final amounts trước release.

### 7.2. PRICE226

Clone độc lập:invoice source có mandatory base price chưa xác định. Quantity 6 không đủ tạo expected amount nếu price thiếu.

Expected diagnosis là pricing/incompletion, không tự dùng400.000 từ main trừ khi clone đã chốt record hợp lệ đó. Nếu data thiếu, ghi blocker cho value bridge; không bịa price để post.

Sau owner sửa, kiểm invoice conditions/net/tax/gross và existing target status trước release.

### 7.3. Thuế trong billing và FI account constraints

Một G/L account tax-relevant có thể yêu cầu valid tax code. SAP nêu cần kiểm tax information trên billing và tax category của G/L khi posting bị chặn. [Billing Documents Blocked for Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ab70b6535fe6b74ce10000000a174cb4.html).

Không bỏ tax category của G/L hoặc gán tax 0 để vượt validation nếu business facts chưa được xác nhận.

### 7.4. TAX226

Clone commercial net 2.280.000 nhưng valid tax code thiếu trong FI-bound data, G/L requires tax code theo fixture.

Readback cần:

~~~text
Billing tax condition/code/base/rate:
Tax country/procedure/date:
G/L tax category:
FI interface message và affected account:
Expected tax treatment do owner xác nhận:
~~~

Tax amount 228.000 trên PDF không tự chứng minh code/accounting data hợp lệ. Sửa derivation/source/process đúng scope rồi release existing document.

### 7.5. Zero-rated hoặc non-taxable không là missing tax

Invoice tax 0 có thể đúng với code/reason hợp lệ. Missing condition/code là vấn đề khác.

Không “sửa” valid non-taxable case bằng tax 10% để account post. Phải có approved country/tax treatment; main tax rate chỉ fixture.

### 7.6. Incomplete payer/company-code data

Payer master có sales-area data chưa đủ cho AR posting nếu required accounting/company-code data thiếu theo scenario.

Tra company assignment, reconciliation account, currency/payment/other mandatory data theo exact error. Không tạo payer mới chỉ để invoice post, vì receivable party sẽ đổi.

Existing billing payer/values cần được đọc; current master update có thể cần supported refresh/correction theo product.

## 8. FI validation, periods và account assignments

### 8.1. Closed period

Posting date/billing date/accounting date behavior cần chốt. Closed posting period có thể làm accounting interface fail dù pricing/accounts đúng.

Không tự mở kỳ hoặc backdate/chọn current date để qua lỗi. FI owner xác nhận authorized posting date/process và reporting impact.

Main2027-02-10 kỳ mở. Clone PERIOD226 dùng date kỳ đóng; expected là blocker hoặc validated alternative date theo authority, không tự A4 PASS.

### 8.2. G/L master readiness

Account được determination tìm thấy nhưng có thể chưa dùng được ở company code hoặc bị posting block/không phù hợp field/tax/currency settings.

Tách:

~~~text
No account determined.
Account determined nhưng master/company-code settings không hợp lệ.
Account determined và ready nhưng account assignment/validation fail.
~~~

Ba outcomes cần owners/actions khác nhau. Không thêm another mapping nếu account đúng nhưng field status sai.

### 8.3. Profit center/segment/CO assignments

FI/CO validation có thể yêu cầu account assignments hoặc derivations theo company/process. Đọc exact message và line context.

Không nhập arbitrary cost center/profit center để document balance. Required object phải đúng business ownership và validity dates, và không mâu thuẫn source/account settings.

Main account assignments hợp lệ; clone CO226 cần expected derivation riêng.

### 8.4. Currency và exchange rates

Thiếu rate/type/date hoặc currency consistency có thể ảnh hưởng posting. So document/local/group currency và conversion direction.

Không dùng current exchange rate ngoài document context để force post old invoice. FI owner chốt date/type/rate; pricing currency conversion và accounting conversion có thể là hai bước khác nhau.

Main VND cùng currency nên no FX difference. Clone FX226 cần dữ kiện riêng trước expected amounts.

### 8.5. Balance và rounding

Một posting balance error cần xem interface line amounts/currencies, tax rounding, custom logic và aggregation. Không thêm suspense line tùy ý để balance.

Nếu supported rounding account/process được thiết kế, dùng đúng rule/evidence. Không coi tolerance là cách bỏ qua wrong tax/discount signs.

### 8.6. Authorization

Exact failure có thể là action authorization, company scope, accounting object hoặc electronic-payment authorization.

Ghi role/action/object/message. Nếu thiếu role, chuyển đúng executor có authority; không dùng broad admin role hoặc API khác để bypass.

Được phép diagnose read-only không đồng nghĩa được release blocked postings. Trong lab, bước mutation chỉ thực hiện theo quyền/process đã chốt.

### 8.7. Custom validation/substitution/extensions

Nếu error từ custom rule, ghi rule ID/message, input fields, expected business reason và owner. Đừng disable rule toàn hệ thống cho một invoice.

Một extension đổi account/assignment/pricing có thể tạo root cause sau source copy. Reproduce trong lab với documented inputs, không đoán direct table fixes.

### 8.8. Không mọi error nằm trong SD

Billing là source nhưng FI validation/CO/master/tax owners có thể cần fix. Functional handoff phải giữ full object chain và business amounts.

Không chuyển chung “FI lỗi” mà thiếu account/message/date. Cũng không sửa Sales source nếu exact error do closed period chưa được phép.

## 9. Release lại existing billing document

### 9.1. Điều kiện trước release

~~~text
Đúng billing ID và relevant FI.
Document chưa canceled.
Target journal existence đã xác minh theo architecture.
Business review/hold đủ điều kiện release.
Root cause đã sửa tại correct origin.
Billing amounts/partners/tax/dates vẫn đúng.
Actual document data đã update nếu process yêu cầu.
Không có job/user/request cạnh tranh chưa xác định.
Role và scope action được phép.
~~~

Không chạy batch release rộng khi chưa biết objects trong scope. Một controlled diagnostic attempt có thể cung cấp exact error; vẫn phải ghi log/state và tránh duplicate actions.

### 9.2. Entry points

SAP hỗ trợ post/release bằng Manage Billing Documents hoặc Change Billing Documents theo deployment; khi có lỗi, reason được hiển thị. Success cần được đọc lại ở status và journal reference. [Posting Billing Documents to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Classic VF02/VFX3 có thể là examples khi tenant cung cấp. Không dùng một transaction code làm prerequisite universal.

### 9.3. Main A4

1. Mở INV226A đã có, không create invoice mới.
2. Đọc lại amount 2.508.000 và item/accounting data.
3. Xác nhận analysis tìm đúng REV226 và DED226 accounts.
4. Execute release/post một lần.
5. Giữ result log/message và target references.
6. Đọc live transfer/posting state.
7. Navigate journal theo company/document/year.
8. So debit/credit amounts/accounts/assignments với fixture.
9. Kiểm no duplicate journal chain ngoài expected.
10. Ghi A4 và tiếp reconciliation.

Success toast chưa thay full readback accounts/customer/tax.

### 9.4. Fix rồi lỗi kế tiếp xuất hiện

Một posting attempt có thể dừng tại lỗi đầu tiên. Sau sửa DED226, nếu period/tax/assignment error mới xuất hiện, ghi blocker mới.

Không gọi fix đầu thất bại chỉ vì có error tiếp theo. Cũng không tuyên bố root cause duy nhất khi chưa release/readback thành công.

Main giả định không có errors khác; actual tenant có thêm phải được ghi trung thực.

### 9.5. Release không đổi commercial quantity

~~~text
Trước release:
Billing 6, gross 2.508.000; stock 14.

Sau release:
Billing vẫn6, gross vẫn2.508.000; stock vẫn14.
Thêm accounting effect của invoice theo expected chain.
~~~

Nếu amounts thay do repricing/update trước release, ghi before/after và approved reason. Không che thay đổi đó dưới nhãn “chỉ release FI”.

### 9.6. Khi document không sửa được

Field có thể không editable theo status/product. Owner chọn supported correction/cancel/recreate hoặc recovery; không direct table update.

Nếu cancel/rebill cần thiết, giữ original/cancellation/source status và automation controls. Default main là fix mapping rồi release existing invoice, không cancel mọi invoice gặp lỗi.

### 9.7. Không manual journal để tạo AR song song

Manual journal có thể làm số dư nhìn đúng nhưng không cập nhật billing posting status/reference/source flow như expected. Invoice release sau đó có thể ghi AR/revenue hai lần.

Special adjustment nếu được business yêu cầu cần documented link, chống duplicate release và reconciliation riêng; bài không dùng làm recovery mặc định.

## 10. Scheduled release và backlog

### 10.1. Release job khác create-billing job

Create job tạo billing từ sources due; release job xử lý billing documents đã tồn tại nhưng chưa post FI.

INV226A đã saved, nên create job không sửa missing DED226 mapping. Không reset source status để tạo lại invoice.

### 10.2. Schedule Billing Release

SAP có Schedule Billing Release để chọn not-posted documents theo reasons và attempts posting; job không tự sửa data/configuration causes. Đọc filters/reasons và result logs. [Schedule Billing Release — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/f76ac64159514ed698e5f2921c7b19d5.html).

Một authorization category có thể liên quan electronic-payment authorization; đọc exact meaning thay vì mặc định thiếu user role.

### 10.3. Run record

~~~text
Job ID/executor:
Selection company/sales org/date/doc IDs/types:
Reasons/categories:
Cutoff/exclusions:
Expected population count/amount:
Fixes đã áp dụng:
Start/end/status:
Per-document success/error:
Target journal references:
Remaining blocked population:
~~~

Job Completed không chứng minh mọi selected invoice posted. Có thể nhiều documents fail hoặc không match selection.

### 10.4. BATCH226

Clone backlog:

| Invoice | Gross | Cause |
|---|---:|---|
| INV226A |2.508.000 |Missing DED mapping đã sửa |
| INV226B |1.100.000 |Intentional hold chưa approved |
| INV226C |550.000 |Period closed chưa giải quyết |
| PRO226D |300.000 |Non-FI pro forma |

Scope release chỉ A theo conditions fixture. B giữ, C blocked, D không thuộc backlog phải FI.

Tổng regular pending A+B+C4.158.000; releasable 2.508.000. Không cộng pro forma để báo amount phải post ngay.

### 10.5. Retry theo cause

| Cause | Retry có ý nghĩa khi |
|---|---|
| Missing mapping/data |Sau fix/readback hoặc controlled diagnosis |
| Intentional hold |Đủ release condition/authority |
| Closed period |Có authorized period/date decision |
| Lock/temporary issue |Đã check target và supported retry condition |
| Non-FI/canceled |Không force regular retry |
| Target đã post, status chưa sync |Recovery synchronization, không journal mới |

Repeated jobs không tự sửa master/config. Giữ amount/currency, age, cause, owner, next action và last attempt; không release bỏ controls chỉ vì age cao.

## 11. Timeout, status lag và integration

### 11.1. Target existence trước retry

Timeout có thể là chưa post, đã post nhưng reply chậm, target fail hoặc một layer xong/replication pending.

Không click nhiều lần hoặc create manual journal trước khi tra source reference. Nếu thiếu quyền, ghi UNKNOWN/BLOCKED thay vì no posting.

### 11.2. TIMEOUT226

Release lúc10:00, client timeout. FI JE226A thực tế đã tạo; billing screen lúc10:01 còn old state.

1. Tra FI reference bằng billing/company/year.
2. Kiểm journal amounts/customer/posting time.
3. Refresh/read live billing state.
4. Tra request/job/message ID.
5. Dùng supported sync/recovery nếu mismatch thật.
6. Không manual post thêm2.508.000.

Manual duplicate có thể làm AR 5.016.000 trong fixture sạch. Status display không là authority cho thêm posting.

### 11.3. Source log khác target result

Message delivered hoặc source step xanh chưa luôn chứng minh target FI posted. Giữ correlation/source reference và target result.

Nếu source FI đã post nhưng downstream replication fail, scope là replication, không phải create/release invoice lại.

### 11.4. Central Finance

Central Finance có source journal, target replication/mapping và pending errors riêng. Không thấy target journal chưa chứng minh SD chưa tạo source accounting.

SAP có app xem pending replicated journal entries/error details trong Central Finance. [Manage Pending Journal Entries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/26c2d5e366bc44c1a98f2a9212a0c49d/0f5e79dc1f6d48678c3622d0b8726d70.html).

Main không dùng architecture này. Không chạy source billing release để sửa target mapping khi source đã posted.

### 11.5. Status inconsistency

~~~text
Đúng source/company/year?
Special route invoice list/IDoc?
Cache/extract/cutoff khác?
Cancellation/reversal/clearing links?
Update/integration failure hay actual inconsistency?
Supported recovery/support procedure nào?
~~~

Không sửa status field/delete references trực tiếp. Handoff exact objects/logs; không tạo journal mới để force link.

### 11.6. Không thấy open item

Tra all items, company/customer mapping, year/date và clearing. Journal có thể đã posted rồi cleared.

Main chưa payment nên expected open AR 2.508.000. Clone cleared khác main; open-only absence không là posting failure.

### 11.7. Idempotency

Không giả định mọi API/middleware chống duplicates giống nhau. Request ID mới có thể vẫn cùng business event.

Dùng supported reprocess/release với original billing reference, check target trước/sau. Thiếu recovery procedure thì ghi BLOCKED; không xóa queue rồi post tay tùy ý.

## 12. Reconciliation sau success

### 12.1. Full bridge

~~~text
Invoice 6 EA.
Base 2.400.000−discount 120.000=net 2.280.000.
Tax 228.000; gross 2.508.000.

Customer debit 2.508.000.
Sales-deduction debit 120.000.
Revenue credit 2.400.000.
Tax credit 228.000.

Debit total2.628.000 = credit total2.628.000.
Net revenue 2.280.000.
~~~

Balance0 chưa chứng minh correct accounts/assignments. Wrong G/L vẫn có thể balance.

### 12.2. Payer và account

Kiểm PY226 và expected FI customer mapping. Sales-area account-assignment group không thay company-code data cho AR.

Special head-office/branch/alternative rules cần expected mapping riêng. Main không có; wrong customer fail dù gross đúng.

### 12.3. Account-level readback

| Lớp | Readback |
|---|---|
| Customer |Account/company/gross/currency/terms theo scope |
| Revenue/deduction |G/Ls/sign/value/profit-market assignments |
| Tax |Code/base/amount/account/reporting context |
| Reference |Billing/source/assignment fields |
| Status |Live posted state/journal links |
| Logistics |GI 6/stock 14, no extra movement |
| Output |Version/recipient/status theo configuration |

Không so net 2.280.000 với single revenue line2.400.000 rồi fail nếu deduction 120.000 tách như fixture.

### 12.4. Currency/cutoff

Main cùng VND. Actual multi-currency/ledger phải compare từng view, rate/date/type và rounding.

Billing extract10:00 và FI extract09:59 không cùng cutoff. Tra target/time trước correction; không dùng random FX rate hoặc manual amount để bù mismatch.

### 12.5. Ba loại open

~~~text
Source billing-open quantity 0.
Accounting pending amount 0 sau success.
Customer unpaid/open AR 2.508.000.
~~~

Không đặt nhãn “open0” chung. Billing source6 có thể complete từ A1, FI pending tới A4, payment còn open sau A4.

### 12.6. Output và recognized revenue

Posting có thể trigger output theo configuration; kiểm recipients/version trước batch release. Output fail sau FI success là issue riêng, không default create/reverse invoice.

Main simplified net revenue 2.280.000. Deferred/event-based/RAR recognized revenue có chain riêng; không thấy recognized revenue chưa chứng minh invoice accounting missing.

## 13. Runbook BR226

### 13.1. A1:ghi hiện tượng

1. Xác minh INV226A saved và FI-relevant.
2. Đọc SO226/D226A 6/GI 6.
3. Kiểm amounts đúng fixture.
4. Đọc posting/transfer state và auto setting.
5. Tra target theo company/year/reference.
6. Ghi verified no invoice journal trong fixture.
7. Lưu exact log/cutoff.

Nếu target có, chuyển timeout/status branch; không giữ assumptions missing-journal.

### 13.2. A2:determination

1. Đọc CAG226/MAG226 trong billing.
2. Đọc pricing account keysREV226/DED226.
3. Chạy supported analysis.
4. Ghi keys/access/missing DED mapping.
5. Xác minh other prerequisites của fixture.
6. FI owner xác nhận expected deduction account.
7. Ghi root cause có evidence.

Không dùng generic error category thay analysis.

### 13.3. A3:fix

1. Owner sửa mapping đúng scope lab.
2. Readback key/account.
3. Kiểm G/L ready ở C226.
4. Rerun determination nếu supported.
5. Lưu before/after/change reference.
6. Chưa gọi invoice posted chỉ từ config PASS.

Nếu chỉ được read, hoàn thành handoff và BLOCKED mutation; không tự vượt quyền.

### 13.4. A4/A5:release và close

1. Check target existence lại trước action.
2. Mở existing invoice, kiểm values không đổi ngoài plan.
3. Release/post một lần.
4. Đọc log/status/target journal.
5. Reconcile customer/revenue/deduction/tax/assignments.
6. Confirm billing 6/GI 6/stock 14.
7. Kiểm output/backlog theo scope.
8. Ghi final result/residuals và release object-scoped holds nếu có.
9. Không tạo invoice mới để “test lại” demand đã billed.

## 14. Evidence và handoff

### 14.1. Evidence index

| Mã | Nội dung |
|---|---|
| E-SCOPE |Product/release/company/architecture/roles/cutoff |
| E-OBJECT |Billing type/category/source/GI refs và FI relevance |
| E-STATUS |Field/value/label, lifecycle/posting/clearing distinction |
| E-TARGET |FI search/navigation/existence, company/year/reference |
| E-LOG |Attempt messages/time/job/request/object/line |
| E-DATA |Actual groups/pricing/tax/payer/account data |
| E-ANALYSIS |Keys/access/mappings/results |
| E-FIX |Owner/scope/before-after/change reference |
| E-RELEASE |Existing invoice action/result/journal |
| E-FI |Amounts/accounts/customer/tax/assignments |
| E-FLOW |Source→billing→journal/cancellation/integration |
| E-OUTPUT |Version/recipient/state theo scope |
| E-RESULT |Expected/actual/result/next owner |

Ảnh success thiếu object key chưa đủ. Dùng data lab, không đưa credentials/customer production data vào evidence chia sẻ.

### 14.2. Execution record

~~~text
Case/clone/environment/release/architecture:
Executor/role/cutoff:
Business expectation/FI relevance:
Billing ID/type/source:
Company/year/currency/dates:
Amounts và pricing/tax basis:
Actual status fields/value/labels:
Target existence evidence:
Log message/context:
Account groups/keys/access/mapping:
Root cause confirmed hay hypothesis:
Fix owner/scope/before-after:
Release action/app/API/job:
Target journal/line readback:
Stock/source/billing quantities:
Output/payment/revenue scope:
Result/residuals/evidence/next owner:
~~~

### 14.3. Defect mẫu

~~~text
Title:
INV226A saved nhưng chưa FI do missing deduction mapping.

Preconditions:
Invoice 6/gross 2.508.000; auto attempt fail;
target absence verified; CAG226/MAG226 có trong billing.

Expected:
REV226/DED226 xác định correct accounts, journal fixture bridge.

Actual:
REV226 found, no DED226 record cho effective combination.
Đính exact message/keys/access.

Impact:
Invoice AR/tax/net revenue chưa posted; GI 6/stock 14 đã có.

Request:
SD determination/FI owner fix correct mapping,
release existing invoice và readback một valid journal chain.
~~~

Mẫu mô tả issue, không claim tenant đã có defect.

### 14.4. Blocker mẫu

~~~text
Status:
BLOCKED A4.

Observed:
Mapping/readback PASS; executor thiếu release permission.
Target journal chưa có theo current evidence.

Required:
Authorized executor release exact INV226A, không broad admin role.

Preserved:
Billing 6/gross 2.508.000, stock 14;
source billed, không tạo invoice khác.

Next:
Journal/amount readback sau action được phép.
~~~

### 14.5. Result meanings

PASS: có actual/evidence đáp ứng expected. FAIL: discrepancy confirmed. BLOCKED: thiếu prerequisite/capability/role/data. NOT RUN: chưa chạy/outside scope. UNKNOWN: state chưa xác minh, không đồng nghĩa no posting.

Main PASS không thay Central Finance/payment-card/output branches chưa thực hành.

## 15. Ma trận kiểm chứng đề xuất

Bảng là thiết kế thực hành, không phải execution log. Chỉ đánh PASS sau khi có actual/evidence từ tenant phù hợp.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 |Preflight BR226 |Invoice 6/gross 2.508.000, GI 6/stock 14, scope main đúng |
| T02 |Billing ID chưa tồn tại |Phân biệt source/proposal với saved billing |
| T03 |FI relevance regular invoice |Expected invoice journal theo fixture |
| T04 |PRO226 |No invoice journal có thể đúng design non-FI |
| T05 |Preliminary/simulation |Không coi object trung gian là final invoice FI |
| T06 |MANUAL226 auto off |To be posted có chủ ý; release existing document khi đủ quyền |
| T07 |Type/document hold |Không disable control toàn type để sửa một invoice |
| T08 |Status field context |Đọc field/value/label đúng API/release |
| T09 |Completed non-FI |Không suy target journal chỉ từ lifecycle Complete |
| T10 |Source block khác posting block |Xác định đúng layer/action |
| T11 |Main auto attempt fail |Ghi exact account-determination error và target absence |
| T12 |CAG226/MAG226 |Actual billing groups có; không sửa master groups vô cớ |
| T13 |DED226 missing mapping |Analysis chỉ đúng access/effective keys/account key |
| T14 |REV226 found |Một account đúng chưa chứng minh all lines post được |
| T15 |SD group khác valuation class |GI success không thay invoice determination check |
| T16 |MASTER226 current master khác billing |Đọc copied document data/history trước fix |
| T17 |Fix DED mapping |Correct G/L và key scope, no broad fallback |
| T18 |Account determined nhưng blocked |Tách mapping success và G/L readiness |
| T19 |Tax-code/account error |Kiểm billing tax và FI G/L tax category |
| T20 |PRICE226 incomplete |Không bịa missing price để force post |
| T21 |Payer company-code data thiếu |Correct owner/data, không đổi payer tùy ý |
| T22 |PERIOD226 |Authorized period/date decision, không tự mở kỳ |
| T23 |CO226 assignment error |Valid business object/derivation, không arbitrary assignment |
| T24 |FX226 missing rate/context |Correct currency/date/type trước amounts |
| T25 |Authorization failure |Phân biệt role và electronic-payment authorization |
| T26 |Custom validation |Giữ rule/message/inputs, không disable global |
| T27 |Release existing INV226A |Một valid journal chain, no duplicate invoice |
| T28 |Fix rồi lỗi mới |Ghi blocker tiếp theo, không hide hoặc tuyên bố xong |
| T29 |A4 quantity/stock |Billing 6/stock 14 không đổi bởi FI release |
| T30 |Journal bridge |AR 2.508.000, deduction 120.000, revenue 2.400.000, tax 228.000 |
| T31 |Correct accounts/assignments |Balance0 chưa đủ PASS nếu wrong G/L/customer |
| T32 |BATCH226 |Chỉ A releasable; B hold/C period/D non-FI được phân loại |
| T33 |Scheduled job completed |Đọc per-document result và target refs |
| T34 |TIMEOUT226 target đã post |Không manual post/release duplicate, xử lý sync |
| T35 |Open-item-only không thấy |Tra all items/clearing/company/year |
| T36 |Central Finance target pending |Source journal riêng, recovery replication đúng owner |
| T37 |Cancel trước FI |Không force post canceled pair non-required |
| T38 |Output fail sau FI |Giữ FI result, sửa output riêng |
| T39 |Report joins/cutoff |Không nhân amount theo attempts/items/lines/snapshots |
| T40 |Final acceptance |Full source→billing→FI bridge và residuals có evidence |

### 15.1. Negative reaction phải dựa tenant

Không bịa cùng error string cho mọi release. Missing mapping có thể được hiển thị ở creation/posting log hoặc action release theo app.

Expected invariant của T27 là existing invoice được post đúng một lần, không phải mọi tenant tạo cùng số journal lines hoặc cùng status text.

T22 không yêu cầu luôn đổi posting date. Một authorized decision có thể là chờ kỳ mở; ghi BLOCKED thay vì “fix” bằng ngày tùy ý.

### 15.2. Clones và state

PRO226, MANUAL226, TAX226, PERIOD226 và TIMEOUT226 không cộng dồn vào main. Mỗi clone có starting state/evidence riêng.

Tests config/release/cancel/payment thay state phải được quản lý fixture. Tests chỉ đọc có thể chia sẻ checkpoint khi không đổi dữ liệu.

Không sửa source/billing status trực tiếp để reset test; dùng supported cleanup/correction theo lab process.

## 16. Bài tập tự làm

Giải trước khi đọc phần tự đối chiếu. Dùng main assumptions trừ khi đề nói clone độc lập. Tax/currency/accounts chỉ là fixture.

### A. Saved invoice khác posted invoice

BR226 tại A1 có invoice 6, gross 2.508.000, verified chưa có invoice journal; GI 6 đã post trước.

Tính stock EA, inventory value và GI COGS. Có thể báo invoice AR/revenue đã posted chỉ vì invoice PDF có amount không? Source có tự trở lại billable6 không?

### B. Commercial bridge

Main6 EA, rate 400.000, discount 5%, tax 10% net after discount.

Tính base, discount, net, tax và gross. Viết expected accounting lines theo layout tách sales deduction của fixture và kiểm debit=credit.

### C. Account key bị thiếu

Actual billing có CAG226/MAG226; analysis tìm REV226 account nhưng không tìm DED226 mapping. Current material master có valuation class hợp lệ và GI đã post.

Có nên sửa valuation class hoặc blank customer group không? Cần evidence/owner/fix nào?

### D. Master đúng, billing blank

Clone MASTER226 current payer master có CAG226, nhưng actual billing customer account-assignment group blank.

Có thể kết luận mapping record main thiếu ngay không? Nêu khác biệt input keys và hành động supported cần xác minh trước release.

### E. Intentional manual release

Clone MANUAL226 regular invoice saved, automatic posting off có chủ ý, all data/determination đúng, chưa có journal.

To be posted có tự là error không? Bật automatic posting cho future runs có chứng minh invoice cũ đã posted không? Next action cần gì?

### F. Non-FI và canceled

Hai bài độc lập:

1. PRO226 là pro forma đúng purpose, amount 2.508.000, không accounting-relevant. Cần release để tạo AR không?
2. Regular invoice chưa FI đã canceled đúng supported process; original/cancellation được xác minh không cần journal. Có nên force post để mọi amount đều có FI document không?

### G. Closed period

Clone PERIOD226 accounts/pricing/tax đúng nhưng posting date thuộc kỳ đóng. User đề nghị đổi sang hôm nay hoặc mở kỳ luôn.

Nêu data/authority cần trước quyết định. Nếu chưa có, result của release step là gì?

### H. Tax message

TAX226 có tax amount 228.000 trên billing/output nhưng FI error nói affected G/L cần valid tax code.

Tax amount hiển thị có đủ chứng minh tax data hợp lệ không? Cần so các objects/fields nào? Có nên bỏ tax category của G/L để qua lỗi không?

### I. Timeout

Release INV226A timeout. Sau tra cứu, JE226A đã post đúng bridge, billing screen vẫn old state. Operator định manual journal thêm cùng amounts.

AR sau duplicate manual posting sẽ là bao nhiêu trong fixture sạch? Hướng recovery đúng là gì?

### J. Backlog

BATCH226 có A2.508.000 mapping fixed, B1.100.000 intentional hold chưa approved, C550.000 period closed, D300.000 pro forma.

Tính total regular pending, amount releasable hiện tại và amount không thuộc FI backlog. Job Completed có chứng minh cả bốn đã posted không?

### K. Sau release main

A4 success và journal correct, no payment.

Tính source billing-open quantity, accounting-pending amount, customer open AR và stock. Có được gọi tất cả “open0” không?

### L. Journal balance nhưng wrong account

Journal có đúng amounts và debit=credit nhưng deduction 120.000 vào wrong business G/L, AR ở customer không thuộc expected PY226.

Có đủ PASS không? Nêu evidence/correction concerns khi document đã posted.

### M. Target replication

Central Finance clone:source billing/FI đã posted, target replication pending vì mapping error. Người dùng không thấy journal trong target và muốn release source invoice lại.

Vì sao main recovery không áp dụng? Cần source/target/message evidence nào?

### N. Không thấy open item

User mở customer open-items view không thấy invoice. Billing có posted reference; chưa tra all items hoặc clearing.

Có thể kết luận “chưa có accounting document” không? Nêu filters và facts phải kiểm trước retry.

### O. Job summary

Release job xử lý10 invoice rows:6 success,3 error,1 không đủ selection/prerequisite. Job overall status Completed.

Report cần ghi những totals/results nào thay vì “10 invoices posted”? Có nên chạy create-billing job để sửa3 errors không?

## 17. Tự đối chiếu

| Bài | Kết quả chính |
|---|---|
| A |Stock 14 EA, inventory3.500.000, GI COGS 1.500.000. Invoice journal chưa có nên chưa claim invoice AR/revenue posted. Saved billing có thể đã consume billing eligibility; không tự bill lại6. |
| B |Base 2.400.000, discount 120.000, net 2.280.000, tax 228.000, gross 2.508.000. Debit AR 2.508.000+deduction 120.000=2.628.000; credit revenue 2.400.000+tax 228.000=2.628.000. |
| C |Không sửa valuation class/blank group không liên quan. Giữ exact keys/access/account-key log; FI xác nhận deduction G/L, SD determination owner fix DED mapping đúng scope và release existing invoice. |
| D |Chưa. Billing blank làm effective key khác main; kiểm supported update/copy/master origin và actual document data trước mapping/release. |
| E |Có thể đúng design. Future setting không post invoice cũ tự động theo suy luận; authorized release/reprocessing và target readback cần cho existing invoice. |
| F |Không force FI cho pro forma hoặc canceled pair không required. Xác minh relevance/cancellation state và giữ audit lifecycle. |
| G |Cần exact date/period/company/account context và authorized FI decision/process. Chưa có thì BLOCKED, không tự mở kỳ/chọn ngày. |
| H |Không đủ. So billing tax code/base/procedure/country/date và G/L tax category/FI message; sửa correct data/config theo owner, không bỏ control để bypass. |
| I |AR 5.016.000 nếu duplicate cùng receivable. Không thêm posting; xử lý status/link/synchronization theo supported recovery với JE226A evidence. |
| J |Regular pending 4.158.000; releasable 2.508.000; pro forma300.000 ngoài FI backlog. Job Completed không chứng minh từng document success. |
| K |Source billing-open0, accounting pending 0, customer AR 2.508.000, stock 14. Các dimensions khác nhau, không nhãn open0 chung. |
| L |Không PASS. Correct customer/accounts/assignments là acceptance riêng; posted correction phải có dependencies/cancellation/payment/output plan theo status. |
| M |Source đã posted nên không tạo lại source journal. Tra source IDs/reference, target replication mapping/error/correlation và supported target reprocess. |
| N |Không. Tra all items, company/year/date/customer mapping, journal reference và clearing/reversal; open-only absence không là no posting. |
| O |Ghi selected/attempted/succeeded/failed/excluded theo exact definitions, amounts/currencies và per-document refs/owners. Sửa causes và release existing3, không create invoices mới. |

### 17.1. Main bridge trước và sau release

Trước A4:

~~~text
Logistics:
GI 6 → stock 14.
COGS 1.500.000 đã post theo fixture.

Billing:
Invoice 6/gross 2.508.000 saved.
Invoice AR/revenue/tax journal chưa có theo verified A1.

Source:
Đã có billing 6; không coi source eligible tạo invoice mới.
~~~

Sau A4:

~~~text
Logistics vẫn GI 6/stock 14/COGS 1.500.000.
Invoice vẫn6/gross 2.508.000.
FI invoice:
AR 2.508.000 debit.
Deduction120.000 debit.
Revenue 2.400.000 credit.
Tax 228.000 credit.
~~~

Release bổ sung accounting effect của existing billing, không tạo thêm shipment hoặc customer invoice quantity.

### 17.2. Lời giải chức năng cho bài C

“Payer/material groups trong billing đã có. Analysis chỉ thiếu account cho deduction key của combination hiện tại; cần sửa mapping đúng business account. GI valuation class thành công không chứng minh SD invoice revenue/deduction accounts đúng.”

Câu trả lời nêu object/input/cause/action. Chỉ nói “VKOA thiếu” có thể quá hẹp hoặc sai interface đối với deployment không dùng classic transaction; business evidence vẫn cần như nhau.

### 17.3. Lời giải chức năng cho bài I

“Journal đã post đúng nên đây là mismatch hiển thị/synchronization cần kiểm, không còn là missing-journal case. Giữ original billing và JE reference, tránh manual posting hoặc create invoice thêm.”

Không có target read access thì chưa được nói target đã post hoặc chưa post. Ghi UNKNOWN và chuyển owner, không đoán để tiếp mutation.

### 17.4. Lời giải chức năng cho bài K

“Billing source đã hết quantity chờ bill, accounting release đã xong, nhưng khách vẫn chưa trả2.508.000. Payment open là nghĩa khác với billing/accounting open.”

Điều này giúp business đọc backlog và AR aging mà không coi tất cả invoices chưa paid là transfer errors.

## 18. Triage theo symptom và owner

### 18.1. Bảng triệu chứng

| Symptom | Kiểm đầu tiên | Owner/action thường cần |
|---|---|---|
| Không có accounting number |FI relevance, object category, target search |Billing diagnosis trước mutation |
| To be posted, no error |Auto setting/intentional hold |Authorized release nếu đủ điều kiện |
| Account-determination error |Actual groups/account keys/accesses |SD determination + FI G/L owner |
| Group missing trong billing |Document/master/copy history |Master/document data owner |
| Account found nhưng blocked |Company-code G/L readiness |FI master/config owner |
| Tax-code required |Tax data/G/L tax category |Tax/FI owner |
| Pricing incomplete |Mandatory conditions/procedure/source |SD pricing/data owner |
| Period closed |Date/company/account type/context |FI period/date decision |
| CO/profit-center validation |Affected line/derivation/object validity |FI/CO owner |
| Authorization category |Exact message/payment/action context |Role hoặc payment owner |
| Target có, flow/status không khớp |Refs/cutoff/special posting route |Integration/support recovery |
| Source FI có, Central target thiếu |Replication/error mapping |Central Finance integration |
| Job completed, invoices còn pending |Per-document logs/filter reasons |Release operator + cause owners |
| FI đúng, output fail |Output state/version/recipient |Output owner |
| No open item nhưng journal posted |All items/clearing/filter |FI AR inquiry |
| Recognized revenue chưa có |Revenue process/event chain |Revenue-accounting owner |

Đây là routing guide, không thay root-cause evidence. Một issue có thể cần nhiều owners nhưng phải có người chịu next action.

### 18.2. Handoff tốt hơn một ảnh lỗi

~~~text
Business impact:
Invoice net/gross/quantity và intended accounting.

Exact objects:
Billing/source/GI/company/year/target references.

Observed:
Status fields/value/labels, current target existence,
error message và timestamp.

Confirmed cause:
Keys/account/field/rule có evidence.
Nếu chưa confirmed, nói hypothesis.

Fix requested:
Correct data/config/process, exact scope và owner.

Recovery:
Existing invoice release/reprocess, không duplicate create.

Readback:
Accounts/amounts/customer/tax/status/stock/output.

Remaining:
Blocked data/roles/period/integration hoặc not-run branches.
~~~

Không chuyển “FI lỗi, nhờ xử lý” mà thiếu document/message. Không gửi credentials hoặc customer production data ngoài kênh được phép.

### 18.3. Khi cần support

Nếu source/target states inconsistent dù references đúng và supported processing hoàn tất, owner cần support procedure phù hợp. Thu thập reproducible steps, exact objects/times/logs và product/release.

Không sửa RFBSK/status tables hoặc recreate journal tùy ý. Một apparent inconsistency có thể là special posting route/cutoff; xác minh trước technical escalation.

### 18.4. Impact không chỉ amount

Pending invoice accounting có thể ảnh hưởng AR, tax/revenue reporting, close completeness và customer output. Nhưng không mặc định hàng chưa GI hoặc customer chưa nhận hàng.

Nêu đúng scope:BR226 logistics đã post, invoice FI chưa post. Nếu payment hoặc recognition branch khác, bổ sung facts thay vì mở rộng kết luận từ main.

## 19. Backlog reporting và kiểm soát completeness

### 19.1. Grain tối thiểu

Một backlog row nên đại diện unique billing document hoặc relevant item-level error group, với parent totals không bị nhân:

~~~text
Billing ID/type/category:
Company/sales area/currency:
FI relevance:
Gross/net/tax và quantity/UoM nếu cần:
Lifecycle/transfer/posting state:
Cause category và exact latest error:
Last attempt/job/request:
Owner/next action/target date:
Target journal reference/existence:
Cancellation/grouped-posting context:
Cutoff:
~~~

Không SUM invoice gross mỗi lần log attempt. Một invoice fail5 lần vẫn một obligation, không5 invoices.

### 19.2. Phân loại population

Tách các nhóm có business meaning:

- Regular FI-relevant chưa posted, còn need action.
- Intentional hold chưa đủ release conditions.
- Technical/data/config errors cần fix.
- Unknown target state cần xác minh.
- Non-FI documents.
- Canceled/completed/grouped/special-route cases.
- Posted source nhưng downstream replication pending.

Có thể cùng dashboard nhưng labels/amounts phải rõ. Không báo pro forma như lost revenue posting của main.

### 19.3. Aging và owner

Aging từ billing date/creation/first-failure có meanings khác nhau. Chọn definition và giữ last attempt; retry hôm nay không làm invoice cũ thành issue mới.

Owner/SLA theo cause và business close priorities. Amount lớn không là lý do bypass period/review controls; ưu tiên diagnosis/authorized resolution.

### 19.4. Report joins

Billing header→items→conditions→logs→FI lines có one-to-many relations. SUM header gross trên full join có thể nhân amount.

Aggregate từng measure ở grain riêng hoặc dùng keys/relationships phù hợp. DISTINCT amount không chữa mọi case vì nhiều invoices legitimate có cùng gross.

FI journal có multiple lines cho một invoice; tổng absolute amounts không là invoice gross. Main debit total2.628.000 bao gồm deduction line và không bằng customer gross 2.508.000; chọn measure đúng.

### 19.5. Cutoff và timing

Billing report10:00, FI report09:59 và release10:00:30 không cùng state. Ghi cutoff và event/posting times; reconcile sau processing trước manual correction.

Một target journal posted nhưng status update lag thuộc exception cần follow-up, không tự là new obligation.

### 19.6. Control totals cho main

~~~text
Unique regular invoice count1.
Billing quantity 6/gross 2.508.000.
Pending FI count1 trước A4,0 sau verified success.
Valid invoice journal chain theo main1.
Customer debit 2.508.000.
Net revenue 2.280.000, tax 228.000.
Stock 14 và GI 6 không đổi bởi release.
~~~

Trong grouped architecture, journal count expectation có thể khác; không dùng count1 universal. Main chốt same-system direct posting để test clear.

### 19.7. Closed-loop backlog

Sau fix/release, check invoice ra khỏi pending population đúng filters và có target journal. Nếu dashboard refresh chưa chạy, ghi timing thay vì sửa source.

Remaining blockers cần owner/action/date/evidence. Không xóa row thủ công khỏi report để count0 nếu posting chưa xong.

## 20. Các nhánh cần kế hoạch riêng

### 20.1. Đã posted sai account

Nếu journal đã tạo nhưng business account sai, đó là correction sau posting, không phải missing-accounting release case.

Cần xác minh original/cancellation/credit/rebill khả năng, payment/clearing, tax/eDocument/output và expected final accounts. Không chỉ đổi mapping rồi release lần nữa để tạo entry mới.

### 20.2. Đã paid/cleared

Customer cash receipt có thể là thật dù invoice classification sai. FI owner quyết định reset/reallocate/refund/correction theo facts; không hủy bank receipt mặc định.

Open-item absence có thể do cleared state; tra all items/clearing refs trước diagnosis.

### 20.3. Invoice list

Một invoice có thể được posted trong invoice-list process. Mapping/reference/status có thể khác direct main.

Đọc list/member documents, designated payer và accounting route. Không create journal riêng cho từng member chỉ vì direct link không giống main.

### 20.4. Electronic payment

Payment-card/provider authorization có lifecycle riêng. Accounting release category “authorization” cần exact context.

Không request broad FI role khi missing authorization là payment event; cũng không modify payment data để bypass. Chuyển provider/payment owner với IDs/statuses không chứa sensitive details ngoài scope.

### 20.5. Advanced intercompany hoặc special stock

Business chain có thể gồm customer/intercompany/supplier invoices, stock-in-transit và value-chain documents. Expected accounting source và sequence khác.

Dựng full chain và owner trước recovery; không áp main AR/tax/revenue journal vào mọi type.

### 20.6. External billing/request source

Billing document requests từ external systems có source data/mapping/ack. Nếu request duplicate hoặc final invoice already saved, replay create có thể nguy hiểm.

Xác minh final billing ID, source reference và target journal trước retry. Fix mapping nơi đúng, không duplicate request để lấy invoice accounting.

### 20.7. Revenue accounting

Invoice journal có thể đi deferred accounts hoặc tạo events cho revenue process. Recognized revenue thiếu cần follow-up riêng sau source accounting check.

Không đổi invoice accounts sang revenue trực tiếp chỉ để report có recognized revenue nếu design dùng deferral/performance obligations.

### 20.8. Mass fixes

Một mapping/data change có thể ảnh hưởng nhiều invoices nhưng không tất cả có cùng keys/status. Xác định impacted population, exclusions, sample evidence và per-document release result.

Không bật broad fallback hoặc bỏ hold toàn type để backlog count giảm. Correctness phải giữ qua accounts/partners/tax/dates và architecture.

## 21. Acceptance và kết quả cần bàn giao

### 21.1. Main BR226 đạt khi

- INV226A và FI relevance đã xác minh; source order/delivery/GI refs đúng.
- Initial target absence và actual error có evidence.
- Actual CAG226/MAG226 được đọc, DED226 missing mapping được analysis chứng minh.
- Fix đúng expected account/key scope, no unrelated master/valuation/tax changes.
- Existing invoice được release bằng supported process.
- Target journal/customer/accounts/tax/assignments đúng bridge.
- Net revenue 2.280.000, AR 2.508.000, tax 228.000 theo fixture.
- Billing 6/GI 6/stock 14 không đổi bởi FI release.
- Không duplicate invoice/manual journal/retry posting.
- Backlog/output/residuals được đọc lại theo scope.

Balance0 hoặc statusC một mình chưa đủ. Wrong payer/G/L/tax context vẫn fail.

### 21.2. Final handoff

~~~text
Scope/product/release/architecture:
Business impact/expected FI relevance:
Billing/source/GI IDs:
Original statuses/errors/target existence:
Confirmed cause và analysis keys:
Fix owner/scope/before-after:
Release action/job/request:
Accounting company/document/year/lines:
Quantity/value/accounts/assignments bridge:
Output/payment/revenue scope:
Remaining blockers/not-run branches:
Evidence index/cutoff/next owner:
~~~

Một kết quả có thể là diagnosis complete nhưng release blocked vì quyền/kỳ. Ghi đúng states và next action, không giả PASS cho phần chưa làm.

### 21.3. Năng lực cần giữ

Câu hỏi đầu tiên là “document này có cần FI và target thật sự đang ở đâu?”. Câu hỏi sau cùng là “existing invoice đã tạo đúng accounting effect, accounts và business references chưa?”.

Giữa hai câu hỏi đó, mọi fix/release/retry phải dựa evidence của exact object. Cách làm này giúp tránh biến một missing-accounting symptom thành duplicate receivable hoặc sai account khó truy vết.

## 22. Nguồn tham khảo

Chọn đúng product/deployment/release khi áp dụng:

1. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?advAll=Returns+and+CBAR+Process+&locale=en-US): lifecycle/posting statuses và exceptions.
2. [Billing Document Header — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/cb3caf09bd6749c59f0765981032b74e.html): API status fields/code context.
3. [KBA 2622783 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/2622783): automatic-posting setting.
4. [Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html): posting/cancellation states.
5. [Analyzing Errors in Account Determination — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/a570b6535fe6b74ce10000000a174cb4.html?form=MG0AV3): billing groups và revenue-account analysis.
6. [Setting Up Account Determination — SAP Learning](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b): revenue/deduction/reconciliation/tax account distinctions.
7. [Billing Documents Blocked for Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/ab70b6535fe6b74ce10000000a174cb4.html): account/pricing/incompletion và tax-code checks.
8. [Posting Billing Documents to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html): supported manual posting/release.
9. [Schedule Billing Release — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/f76ac64159514ed698e5f2921c7b19d5.html): release jobs, filters và error categories.
10. [Manage Pending Journal Entries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/26c2d5e366bc44c1a98f2a9212a0c49d/0f5e79dc1f6d48678c3622d0b8726d70.html): Central Finance replication branch.

BR226, account-key aliases, dates, tax rate, amounts, clones và tests là fixture minh họa. Khi thực hành, điền exact lab documents/configuration và actual evidence; không coi expected tables là tenant results.
