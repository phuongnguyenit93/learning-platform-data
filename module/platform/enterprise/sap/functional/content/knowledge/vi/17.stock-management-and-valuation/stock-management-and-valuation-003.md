# Cơ chế account determination theo transaction key và các yếu tố cấu hình liên quan

Một lần nhận hàng có thể ghi vào tài khoản tồn kho, GR/IR và chênh lệch giá. Một lần xuất kho có thể ghi vào cùng tài khoản tồn nhưng đối ứng là chi phí tiêu dùng, hủy hàng hoặc chênh lệch kiểm kê. Movement type là đầu mối quan trọng, nhưng không đủ để đọc ra toàn bộ tài khoản G/L.

Mục tiêu của bài là giải thích và kiểm chứng chuỗi **nghiệp vụ → giao dịch có giá trị → transaction/event key → các chiều xác định tài khoản → G/L đã post**. Người học cần đối chiếu cấu hình với material, tổ chức và chứng từ MM–FI, đồng thời phân biệt việc tìm tài khoản với việc tính số tiền.

Bài thuộc SAP Functional, phạm vi tồn kho và định giá, liên quan mua hàng, kiểm soát chi phí, sản xuất và logistics. Case AD03 dùng dữ liệu giả lập tự chứa; các mã và tài khoản phải map vào môi trường thử, không phải tài khoản mặc định của SAP hay hệ thống đã được thực thi.

## 1. Account determination giải quyết câu hỏi nào?

### 1.1. Chọn tài khoản không phải toàn bộ quá trình hạch toán

Một posting cần nhiều quyết định:

| Quyết định | Ví dụ câu hỏi |
|---|---|
| Có cập nhật lượng không? | Giao dịch có làm tăng/giảm stock quantity không? |
| Có cập nhật giá trị không? | Đây là movement được định giá hay chỉ chuyển lượng? |
| Các loại dòng hạch toán nào cần phát sinh? | Inventory, GR/IR, consumption, price difference? |
| Giá trị từng dòng là bao nhiêu? | Standard price, moving average, PO/invoice value, tỷ giá? |
| Tài khoản nào nhận từng dòng? | BSX vào inventory G/L nào, GBB vào expense G/L nào? |
| Đối tượng quản trị nào đi cùng? | Cost center, order, WBS, profit center theo derivation nào? |
| Có được phép post không? | Kỳ, quyền, G/L master và dữ liệu bắt buộc có hợp lệ không? |

Account determination trong bài tập trung vào chọn G/L cho các dòng tự động của MM. Một số lỗi nằm ở bước khác: đúng G/L nhưng sai valuation amount, thiếu cost center, account bị khóa hoặc kỳ chưa mở.

Không sửa OBYC chỉ vì một chứng từ có số tiền sai. Ngược lại, số tiền cân nợ/có không chứng minh tài khoản đã đúng.

### 1.2. Ba câu kiểm độc lập

~~~text
Account: chọn đúng G/L theo nghiệp vụ và cấu hình chưa?
Amount: giá trị/currency/sign có đúng valuation và source documents chưa?
Assignment: cost object và các chiều tổ chức có đúng chưa?
~~~

Ví dụ xuất 5 EA × 100.000 vào G/L hủy hàng thay vì tiêu dùng cost center:

- Amount 500.000 có thể đúng.
- Inventory credit có thể đúng.
- Expense account và mục đích nghiệp vụ vẫn sai.

Một accounting document balanced chỉ đạt cân tổng; chưa đạt phân loại kinh tế.

### 1.3. Phạm vi MM khác các nguồn tài khoản khác

Không phải mọi dòng trong chứng từ liên quan vật tư đều tìm tài khoản qua cùng bộ MM automatic postings.

| Dòng/nguồn | Cần đọc |
|---|---|
| Inventory/GR-IR/offset/price difference MM | Transaction key và các rules/dimensions liên quan |
| Supplier payable | Supplier/business partner và reconciliation account, quy trình FI |
| Tax | Tax code/procedure và tax account determination theo scope |
| PO có account assignment | G/L/cost object của item và logic đề xuất/kiểm tra tương ứng |
| Revenue billing SD | Account determination của SD trong billing, không thay bằng BSX |
| Bank/payment | FI/payment configuration riêng |
| Actual costing hoặc closing | Keys/processes và cấu hình chuyên biệt của closing |

Bài không dùng một bảng tài khoản MM để giải thích thay cho mọi dòng supplier, thuế, doanh thu và ngân hàng.

## 2. Chuỗi từ business event đến G/L

### 2.1. Mô hình kiểm chứng

~~~mermaid
flowchart LR
    A["Nghiệp vụ và chứng từ nguồn"] --> B["Movement / invoice context, quantity-value update"]
    B --> C["Value string và posting transactions"]
    C --> D["Transaction/event key"]
    D --> E["Rules: những chiều cần phân biệt"]
    E --> F["Chart, grouping, modifier, class, debit/credit"]
    F --> G["G/L được chọn"]
    G --> H["Kiểm G/L master, assignments, periods"]
    H --> I["Accounting document thực tế"]
~~~

Sơ đồ là mô hình chẩn đoán chức năng, không phải cam kết thứ tự gọi chương trình nội bộ. Giao dịch có thể phát sinh nhiều keys/dòng; không hiểu đây là chuỗi mỗi movement luôn trả đúng một G/L.

### 2.2. Transaction/event key là gì?

Transaction key, còn gọi transaction/event key, biểu diễn loại posting kinh tế mà hệ thống cần xử lý. Các ví dụ quen thuộc:

| Key | Ý nghĩa thường gặp |
|---|---|
| BSX | Stock posting |
| WRX | GR/IR clearing |
| GBB | Offsetting entry cho inventory posting |
| PRD | Price differences |
| KDM | Exchange rate differences trong scenario liên quan |
| KON | Consignment liabilities trong scenario liên quan |
| UMB | Gain/loss from revaluation trong scenario liên quan |

Bảng giúp nhận diện, không phải danh mục đầy đủ. Một key không xuất hiện trong mọi lần dùng một movement; phải có điều kiện nghiệp vụ/valuation làm dòng đó phát sinh.

SAP mô tả value string chứa các transaction/event keys thay vì số tài khoản cụ thể, nhờ đó cùng loại posting có thể dùng chart of accounts và tài khoản khác nhau. [Setting Up Account Determination for Specific Transactions — SAP Learning](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/setting-up-account-determination-for-specific-transactions).

### 2.3. Value string không phải số G/L

Value string mô tả tổ hợp posting transactions có thể cần cho một quá trình. Các keys trong đó được dùng để tìm tài khoản qua cấu hình.

Không tạo một transaction key mới hoặc sửa value string chuẩn chỉ để phân biệt hai expense accounts nếu cơ chế account grouping/rules đã đáp ứng. Chọn phương án cấu hình được sản phẩm hỗ trợ; changes sâu hơn cần thiết kế riêng, không thuộc bài thực hành cơ bản.

Một cách đọc hợp lý:

~~~text
Nhận hàng stock theo PO:
có thể cần BSX và WRX;
nếu có chênh lệch theo valuation, có thể cần thêm PRD.

Xuất dùng stock:
có thể cần BSX và GBB;
GBB được phân biệt thêm theo mục đích bằng modifier liên quan.
~~~

Không viết công thức “101=BSX” rồi bỏ dòng WRX/chênh lệch hoặc bối cảnh account assignment.

### 2.4. Movement type không phải transaction key

Movement type điều khiển hành vi giao dịch vật tư cùng nhiều chỉ báo khác, gồm special stock, source/reference, quantity/value update và account grouping trong scenario.

Một movement 201 trong stock sở hữu và một movement 201 có special stock K không được coi giống hệt chỉ vì cùng ba chữ số. Tương tự, invoice receipt không phải một goods movement nhưng vẫn có tác động account determination của MM–FI.

Cần giữ đủ context:

~~~text
Movement / business transaction:
Reference document:
Special stock:
Quantity/value update:
Material/plant/valuation type:
PO account assignment:
Price control và các giá liên quan:
~~~

### 2.5. Transaction key khác posting key

| Thuật ngữ | Vai trò |
|---|---|
| Transaction/event key, ví dụ BSX | Xác định loại posting và tìm G/L theo MM rules |
| Posting key trong FI | Điều khiển loại tài khoản, nợ/có và field control theo thiết kế FI |
| Movement type | Điều khiển giao dịch vật tư và context liên quan |
| Account grouping/general modifier, ví dụ VBR | Phân nhỏ một transaction key trong scenario |
| G/L account | Tài khoản cụ thể được dùng trong chart/company code |

Một FI debit line không có nghĩa transaction key tên “Debit”. Debit/credit có thể là một chiều phân biệt trong account determination cho key được hỗ trợ; đó vẫn khác posting key.

Không thay posting key để chữa tài khoản GBB sai modifier. Phải truy nguồn cấu hình đã chọn G/L.

## 3. Các chiều xác định tài khoản

### 3.1. Công thức khái niệm có điều kiện

~~~text
G/L cho một posting transaction
  = kết quả tra theo chart of accounts
    + transaction/event key
    + những chiều mà rules của key thực sự sử dụng.

Các chiều có thể liên quan:
  valuation grouping code,
  general/account modification,
  valuation class,
  debit/credit distinction.
~~~

Dấu “+” chỉ tổ hợp điều kiện, không phải phép cộng số. **Không phải key nào cũng dùng mọi chiều**. Phải đọc rules của từng key trong chart/cấu hình thực tế.

Một field trống do chiều không dùng không được hiểu tùy ý là wildcard “áp cho tất cả”. Đọc ý nghĩa và cách maintain của công cụ; không tự tạo dòng trống để chữa mọi tổ hợp thiếu.

### 3.2. Chart of accounts

Company code có chart of accounts được gán trong FI. Account determination phải tìm G/L trong đúng chart.

Hai company codes cùng chart có thể chia sẻ một số settings nhưng còn phụ thuộc valuation grouping và rules. Hai chart khác nhau cần mapping riêng dù số material, class và group trùng.

Một G/L số 150300 trong chart ZC03 không tự chứng minh số đó tồn tại hoặc có cùng ý nghĩa ở ZD03. Kiểm chart-level và company-code-level master tương ứng.

### 3.3. Valuation area

Valuation area là cấp tổ chức quản lý valuation của vật tư. Trong các phạm vi S/4HANA on-premise/private có thể cần kiểm valuation level plant/company code; không thay level sau khi đã có dữ liệu như một sửa lỗi tài khoản thường lệ.

SAP Learning giải thích chart, valuation area và valuation grouping trong account determination; khi valuation area là company code, không có phân biệt account theo plant theo cách plant valuation cung cấp. [Determining the Relevance of Company Codes and Valuation Areas — SAP Learning](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/determining-the-relevance-of-company-codes-and-valuation-areas).

Với Public Cloud, tài liệu được tham chiếu xác định mỗi plant là một valuation area. Phải xác nhận đúng deployment, không lấy lựa chọn của sản phẩm khác để thiết kế tenant. [Setting Up Account Determination — SAP Learning](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).

### 3.4. Valuation grouping code khác valuation area

Valuation grouping code, thường gọi valuation modification trong màn hình account determination, nhóm các valuation areas cần dùng cùng logic tài khoản.

Ví dụ hai plants P103/P203 đều thuộc grouping 9001. Nếu cùng chart, key, class và các chiều còn lại, chúng có thể cùng tìm G/L theo một tổ hợp mapping.

Không kết luận hai plants dùng cùng G/L chỉ vì cùng company code; kiểm valuation area/grouping thực sự. Cũng không kết luận grouping 9001 ở hai chart khác nhau là cùng mapping toàn cục.

Nếu rule của một key không dùng valuation grouping, đổi grouping của plant không làm key đó chọn khác account theo chiều này.

### 3.5. Valuation class

Valuation class nhóm materials có yêu cầu account determination tương tự. Đây là dữ liệu valuation/accounting của material theo cấp valuation liên quan.

- Hai materials cùng material type có thể có classes khác nếu được phép.
- Hai material types có thể dùng cùng class nếu quan hệ cho phép.
- Class ảnh hưởng key nào còn tùy rules.
- Cùng material ở các valuation areas có thể có dữ liệu valuation khác; đọc đúng area.

Không lấy material group hoặc purchasing group thay valuation class. Chúng có thể phục vụ reporting/derivation khác nhưng không tự là cùng field.

### 3.6. Account category reference và material type

Account category reference liên kết material/product type với các valuation classes được phép. Nó giúp kiểm soát lựa chọn class trong master; không phải một G/L account.

SAP mô tả quan hệ này và việc classes được phép phụ thuộc product type thông qua account category reference. [Configuration for Product Master Data — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/12bab35139d44796a36d52717c4b1a48.html).

Chuỗi gián tiếp:

~~~text
Material type -> account category reference -> các classes được phép.
Material valuation record -> class thực tế được lưu.
Class thực tế + transaction rules -> mapping G/L.
~~~

Gán material type vào reference không tự tạo một G/L mapping và không bảo đảm user đã chọn đúng class. Không đổi material type chỉ để làm một lỗi missing account biến mất.

### 3.7. Account grouping/general modifier

General modification, account modification hoặc account grouping code là cách phân nhỏ key theo mục đích giao dịch.

Ví dụ thường gặp trong context phù hợp:

| Key/modifier | Mục đích tham khảo |
|---|---|
| GBB/VBR | Tiêu dùng nội bộ cho cost center/order theo giao dịch liên quan |
| GBB/VNG | Scrapping |
| GBB/INV | Inventory differences |
| GBB/BSA | Initial stock entry theo quy trình liên quan |

SAP Learning trình bày modifier giúp tách các expense accounts dùng cùng GBB và việc derivation phụ thuộc movement cùng các indicators. [Subdividing a Transaction with the Account Grouping Code — SAP Learning](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/subdividing-a-transaction-with-the-account-grouping-code_b471cc3a-c757-43dd-b0f0-18294f8d7d37).

Các mã trên không phải field người dùng chọn tùy ý để có tài khoản mong muốn. Nếu business event là consumption nhưng hệ thống ra scrap modifier, kiểm movement/context và configuration source trước.

### 3.8. Debit/credit distinction

Một key có thể dùng cùng account cho cả hai chiều hoặc dùng account khác cho debit và credit nếu rule hỗ trợ và được cấu hình.

Ví dụ fixture AD03 tách PRD debit vào expense và PRD credit vào income. Không vì thấy PRD mà luôn ghi nợ expense.

Đảo chứng từ không được kiểm bằng giả định “tất cả phải vào cùng account đảo dấu” nếu configuration phân biệt debit/credit hoặc quy trình reversal có logic khác. Đọc chứng từ thực tế và thiết kế reversal của scenario.

## 4. Những yếu tố ảnh hưởng nhưng không phải chiều mapping phổ quát

### 4.1. Price control và valuation amount

Price control S/V ảnh hưởng amount và việc phát sinh difference lines. Nó không được coi là một cột bắt buộc trong mọi lookup OBYC.

Ví dụ:

- Material S: receipt theo PO 110.000 nhưng standard 100.000 có thể tạo inventory 100.000 và price difference 10.000 mỗi EA.
- Material V với đủ điều kiện fixture: receipt có thể cập nhật inventory theo purchase value.
- Invoice difference có thể vào inventory hoặc difference account tùy price control/stock coverage và các điều kiện thực tế.

Tài khoản nào là câu hỏi mapping; bao nhiêu value và có cần PRD không là câu hỏi valuation/posting logic. Kiểm cả hai.

### 4.2. Split valuation

Với split valuation, valuation type có thể có accounting data/valuation class riêng. Khi giao dịch chọn partial stock, cần lấy class đúng type thay vì mặc định class của header.

SAP mô tả mỗi valuation type có accounting data và có thể dùng classes khác nhau; giao dịch valuation xử lý tại partial-stock level. [Configuring Split Valuation — SAP Learning](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/configuring-split-valuation).

Valuation type không phải lúc nào cũng là một cột trực tiếp trên màn hình account mapping; ảnh hưởng có thể qua class/type data. Giữ cả type và class trong trace.

### 4.3. Special stock và ownership

Consignment, sales order stock hoặc project stock có thể dùng posting logic và valuation context khác own stock. Không áp một kết quả stock thường cho mọi special stock.

Ví dụ receipt K không định giá trong luồng supplier consignment chuẩn khác receipt own stock có BSX/WRX. Issue từ K có thể liên quan consignment liability; không tự ghi credit BSX như thể xuất own inventory.

Cần thêm fixture và references riêng cho special stock. Bài chính dùng own stock, không có E/Q/K.

### 4.4. Account assignment của PO và cost object

PO mua trực tiếp cho cost center/project có G/L và cost object trên account assignment. Nguồn đề xuất G/L và logic post có thể khác PO stock không account assignment.

Không dùng ca GR stock của bài để khẳng định mọi PO consumption luôn đi BSX/WRX/PRD y hệt. Đọc item category, account assignment category, valuated/nonvaluated GR và source G/L thực tế.

Cost center không tự là số G/L. Một account đúng có thể vẫn cần cost object hợp lệ; lỗi thiếu đối tượng CO không được chữa bằng chuyển sang account không liên quan.

### 4.5. G/L master, field status và kỳ

Sau khi tìm được G/L, posting vẫn phải đáp ứng:

- Account tồn tại trong chart và được mở cho company code.
- Không bị khóa/xóa theo trạng thái cấm.
- Loại account và thiết lập liên quan phù hợp.
- Field status và dữ liệu nguồn không xung đột.
- Cost object/profit center và các derivations cần thiết hợp lệ.
- Kỳ được phép, user có quyền.
- Currency/ledger và validation/substitution trong scope được đáp ứng.

Tìm được mapping là một checkpoint, không phải bảo đảm end-to-end post thành công.
## 5. Case AD03: cấu hình giả lập để tự truy tài khoản

### 5.1. Phạm vi và tổ chức

Không có PRACTICE_CONTEXT riêng được cung cấp; AD03 là fixture học tập tự chứa. Mọi mã G/L trong bài chỉ là ví dụ; không phải hệ thống tài khoản pháp định hoặc mapping có sẵn.

| Đối tượng | Assignment giả lập |
|---|---|
| Company C103 | Chart ZC03 |
| Company C203 | Chart ZD03 |
| Plant P103 | C103, valuation area P103, grouping 9001 |
| Plant P203 | C103, valuation area P203, grouping 9001 |
| Plant P303 | C103, valuation area P303, grouping 9002 |
| Plant P403 | C203, valuation area P403, grouping 9001 |

Fixture dùng valuation ở plant. Không thay valuation level của tenant để ép giống bài; map một tập tổ chức thử tương đương và ghi rõ khác biệt nếu có.

Các plants P103/P203/P303 cùng chart không có nghĩa mọi key phải cùng account. P403 có grouping 9001 giống P103 nhưng chart khác, nên không được dùng mapping ZC03 theo thói quen.

### 5.2. Materials và giả định valuation

| Material | Class | Price control | Giá fixture/1 EA | Dùng cho |
|---|---:|---|---:|---|
| MAT-A03 |3003 |S |100.000 |Stock GR/GI và price differences |
| MAT-B03 |3013 |S |200.000 |Phân biệt class |
| MAT-V03 |3003 |V |Theo receipt trong nhánh, tồn đầu 0 |Đối chiếu S/V |
| MAT-X03/INT |3003 |Theo fixture riêng |Nêu ở nhánh |Split valuation |
| MAT-X03/EXT |3013 |Theo fixture riêng |Nêu ở nhánh |Split valuation |

Material type thử cho MAT-A03/MAT-B03 được map tới account category reference cho phép cả 3003 và 3013. Điều đó chỉ xác nhận có thể chọn class; class thực tế mỗi material phải đúng bảng.

Các nhánh độc lập trừ khi ghi rõ chuỗi GR→IR. Không lấy stock hoặc price của một nhánh làm đầu kỳ cho nhánh khác.

Giả định chung:

~~~text
Currency: VND.
Base UoM: EA, price unit 1 EA.
Không tax, FX, freight, discount hoặc rounding difference.
Không special stock hoặc account assignment trên PO stock chính.
Không actual costing/period-end revaluation trong cửa sổ test.
Không negative stock hoặc giao dịch ngoài scope.
Kỳ thử và user được phép.
Không payment trừ khi có dữ kiện riêng.
Valuated receipt được map đúng scenario.
~~~

Nếu tenant có purchase account management hoặc local postings thêm, cần ghi scope và expected bổ sung. Không xóa lines thực tế khỏi evidence để làm chứng từ có đúng số dòng của ví dụ.

### 5.3. Rules trong fixture

| Key | Chart | Valuation grouping | General modifier | Valuation class | Debit/credit account riêng |
|---|---|---|---|---|---|
| BSX |Có |Có |Không dùng |Có |Không tách trong fixture |
| WRX |Có |Không dùng |Không dùng |Không dùng |Cùng account |
| GBB |Có |Có |Có |Có |Hai chiều được maintain cùng account theo từng row |
| PRD |Có |Có |Không dùng trong fixture |Có |Có tách debit/credit |

Đây là **rules giả lập được chốt cho case**, không phải khẳng định rules mặc định của mọi SAP system. Khi chạy tenant, phải đọc rules thật trước khi dùng bảng accounts.

Ký hiệu “—” ở bảng mapping dưới có nghĩa **chiều không dùng trong fixture**; không phải một wildcard người học cần nhập nguyên dấu gạch vào SAP.

### 5.4. Mapping inventory và GR/IR

| Chart | Key | Grouping | Modifier | Class | Account |
|---|---|---|---|---:|---:|
| ZC03 |BSX |9001 |— |3003 |150300 |
| ZC03 |BSX |9001 |— |3013 |150310 |
| ZC03 |BSX |9002 |— |3003 |150320 |
| ZD03 |BSX |9001 |— |3003 |151300 |
| ZC03 |WRX |— |— |— |190300 |
| ZD03 |WRX |— |— |— |191300 |

Tài khoản 150300,150310,150320,151300 là inventory labels của fixture.190300/191300 là GR/IR labels. Account master phải có ý nghĩa và được phép post đúng vai trò khi map.

### 5.5. Mapping GBB

| Chart | Grouping | Modifier | Class | Debit account | Credit account |
|---|---|---|---:|---:|---:|
| ZC03 |9001 |VBR |3003 |610300 |610300 |
| ZC03 |9001 |VBR |3013 |610310 |610310 |
| ZC03 |9001 |VNG |3003 |619300 |619300 |
| ZC03 |9001 |INV |3003 |619310 |619310 |
| ZC03 |9001 |BSA |3003 |399300 |399300 |
| ZC03 |9002 |VBR |3003 |610320 |610320 |

Mapping không có tất cả tổ hợp có thể nghĩ ra. Ví dụ chưa có GBB/VNG cho grouping 9002/class 3003. Khi cần nghiệp vụ đó, phải có thiết kế và mapping hợp lệ; không tự dùng row 9001 như fallback.

Fixture diễn giải:

~~~text
610300/610310/610320: consumption accounts theo nhóm tương ứng.
619300: scrap expense.
619310: inventory difference.
399300: initial stock offset theo scope thử.
~~~

Tên/số chỉ phục vụ bài; không dùng 399300 để cân mọi sai lệch.

### 5.6. Mapping PRD tách debit và credit

| Chart | Grouping | Modifier | Class | Debit PRD | Credit PRD |
|---|---|---|---:|---:|---:|
| ZC03 |9001 |— |3003 |620300 |720300 |
| ZC03 |9001 |— |3013 |620310 |720310 |

620xxx biểu diễn price difference expense của fixture;720xxx biểu diễn price difference income. Không áp cách đánh số này vào doanh nghiệp thật.

Nhánh cần PRD nhưng tổ hợp chưa maintain phải được phát hiện. Không đổi material sang V để tránh lỗi nếu nghiệp vụ và master policy yêu cầu S.

### 5.7. Supplier account nằm ngoài mapping này

Trong nhánh invoice, dùng supplier SUP-AD03 có payable/reconciliation account giả lập 331300 theo master FI. Account 331300 không được tìm bằng BSX/WRX/GBB/PRD của bảng trên.

Không nhập supplier payable vào WRX chỉ để invoice có thể post. Hai tài khoản có vai trò khác nhau, dù đều có thể có credit balance trong những thời điểm khác nhau.

## 6. Nhánh GR-S: receipt theo PO với standard price

### 6.1. Dữ kiện

Nhánh GR-S độc lập:

- Plant P103 → C103 → chart ZC03.
- Grouping 9001.
- MAT-A03, class 3003, price control S 100.000/EA.
- Tồn đầu 0.
- PO stock không account assignment:10 EA × 110.000 = 1.100.000.
- GR đủ 10 EA; không tax/FX/freight.
- Không invoice/issue trước checkpoint đầu.

### 6.2. Truy tài khoản từng dòng

| Dòng cần post | Key | Các chiều dùng trong fixture | G/L |
|---|---|---|---:|
| Inventory debit |BSX |ZC03/9001/class 3003 |150300 |
| GR/IR credit |WRX |ZC03; grouping/class không dùng |190300 |
| Price difference debit |PRD |ZC03/9001/class 3003/debit |620300 |

Tính giá trị:

~~~text
Inventory =10 × 100.000 = 1.000.000.
PO/GR clearing value =10 × 110.000 = 1.100.000.
Price difference debit =1.100.000 -1.000.000 = 100.000.
~~~

Bút toán expected:

~~~text
Nợ 150300 / BSX: 1.000.000
Nợ 620300 / PRD:   100.000
    Có 190300 / WRX:1.100.000
~~~

Nợ tổng 1.100.000 bằng có 1.100.000. Nhưng vẫn cần kiểm từng account; không chỉ nhìn document balanced.

### 6.3. Checkpoint sau GR

| Chỉ tiêu | Expected |
|---|---:|
| Stock quantity |10 EA |
| Inventory value |1.000.000 |
| Standard price |100.000/EA |
| GR/IR credit |1.100.000 |
| PRD debit |100.000 |
| Supplier AP do nhánh này |0 trước invoice |

PO price 110.000 không tự đổi standard price 100.000. Nếu inventory bị ghi 1.100.000 trong fixture S, kiểm valuation data/source trước khi đổ lỗi BSX mapping.

Nếu PRD tìm đúng 620300 nhưng amount sai, mapping chưa chắc sai. Kiểm standard price, quantity, price unit, valuation date và source value.

## 7. Nhánh IR-S: invoice tiếp theo của GR-S

### 7.1. Dữ kiện nối tiếp có chủ đích

Chỉ nhánh này nối từ GR-S:

- Đã GR 10 EA như phần 6, GR/IR credit 1.100.000.
- Supplier invoice 10 EA × 112.000 = 1.120.000.
- Không tax, FX, payment hoặc issue.
- Material vẫn S 100.000.
- Invoice/tolerance được xử lý theo môi trường thử; giả định được post hợp lệ để kiểm bút toán.

### 7.2. Expected amount và source account

~~~text
GR/IR được clearing theo scope:1.100.000.
Invoice value:1.120.000.
Invoice price difference debit:20.000.
~~~

Bút toán:

~~~text
Nợ 190300 / WRX: 1.100.000
Nợ 620300 / PRD:    20.000
    Có supplier AP / recon 331300:1.120.000
~~~

WRX được dùng ở GR và IR để đối chiếu scope tương ứng; supplier AP có nguồn từ supplier master/FI, không phải row PRD.

### 7.3. Đối chiếu chuỗi GR→IR

~~~text
Inventory value còn:1.000.000.
PRD debit lũy kế:100.000 + 20.000 = 120.000.
GR/IR net:0 theo cùng quantity/value scope.
Supplier payable:1.120.000 credit trước payment.
~~~

Tổng principal invoice 1.120.000 bằng inventory 1.000.000 +PRD 120.000 trong fixture. Không cộng GR/IR credit gốc 1.100.000 lần nữa sau khi đã có debit clearing.

Nếu invoice bị block bởi tolerance, phân biệt trạng thái blocked/payment block với việc accounting đã post hay chưa theo trường hợp thực tế. Bài không yêu cầu bypass tolerance để lấy document.

## 8. Các nhánh đối chiếu account và amount

### 8.1. GR-LOW: PRD credit

Clone độc lập của GR-S:

-10 EA MAT-A03, S 100.000.
- PO/GR price 90.000/EA.
- Không invoice.

Expected:

~~~text
Nợ 150300 / BSX:1.000.000
    Có 190300 / WRX:900.000
    Có 720300 / PRD credit:100.000
~~~

PRD credit tra 720300 theo rule fixture. Không ghi có 620300 chỉ vì 620300 từng xuất hiện ở nhánh debit.

Total nợ 1.000.000 bằng tổng có 1.000.000; inventory vẫn theo standard value. Đây là ca cần kiểm đúng phía debit/credit trong mapping.

### 8.2. GR-V: cùng class, amount khác

Nhánh độc lập:

- P103, MAT-V03, class 3003, V.
- Tồn đầu 0.
-10 EA receipt theo PO 110.000.
- Không chênh lệch khác, không actual costing trong cửa sổ.

Expected giản lược:

~~~text
Nợ 150300 / BSX:1.100.000
    Có 190300 / WRX:1.100.000
~~~

Trong fixture, không có PRD 100.000 như GR-S. Cùng class và BSX mapping nhưng inventory amount khác vì valuation. Đây là bằng chứng **mapping tài khoản và tính value là hai kiểm khác nhau**.

Không mở rộng kết luận “V không bao giờ có PRD”. Stock coverage, invoice differences và các điều kiện khác có thể cần difference posting trong scenario tương ứng.

### 8.3. CLASS: đổi material class

Nhánh độc lập tại P103:

- MAT-B03 class 3013, S 200.000.
- Nhận 5 EA ở PO 200.000, không difference.
- Chart/grouping không đổi.

Expected:

~~~text
Nợ 150310 / BSX:1.000.000
    Có 190300 / WRX:1.000.000
~~~

BSX đổi theo class; WRX giữ 190300 vì fixture WRX không dùng class. Không kỳ vọng mọi key đều đổi khi class đổi.

### 8.4. SAME-GROUP: plant khác, cùng grouping

Nhánh độc lập tại P203:

- MAT-A03 class 3003, S 100.000.
- Receipt 10 EA giá 100.000.
- Chart ZC03, grouping 9001.

Expected inventory 150300 và WRX 190300, mỗi bên 1.000.000. P203 khác plant nhưng cùng các chiều mapping dùng cho keys.

Cần đọc material valuation data tại P203, không mặc định giống P103 chỉ vì cùng material ID. Fixture đã yêu cầu class/price giống; nếu master thực tế khác, expected phải điều chỉnh trước khi test.

### 8.5. OTHER-GROUP: cùng chart, grouping khác

Nhánh độc lập tại P303:

- MAT-A03 class 3003, S 100.000.
- Receipt 10 EA giá 100.000.
- Chart ZC03, grouping 9002.

Expected:

~~~text
Nợ 150320 / BSX:1.000.000
    Có 190300 / WRX:1.000.000
~~~

BSX dùng grouping nên đổi; WRX không dùng grouping trong fixture nên giữ account. Không thêm row WRX theo 9002 nếu rules không dùng chiều đó chỉ vì muốn bắt chước BSX.

### 8.6. OTHER-CHART: cùng grouping code nhưng chart khác

Nhánh độc lập tại P403:

- C203/chart ZD03/grouping 9001.
- MAT-A03/class 3003/S 100.000.
- Receipt 10 EA giá 100.000.

Expected:

~~~text
Nợ 151300 / BSX:1.000.000
    Có 191300 / WRX:1.000.000
~~~

Không chọn 150300/190300 của chart ZC03. Grouping 9001 chỉ có nghĩa trong tổ hợp tra đúng chart/rules; không phải tài khoản dùng chung toàn hệ thống.

## 9. Nhánh GBB: cùng inventory, đối ứng khác

### 9.1. Dữ kiện chung của các ca GI

Mỗi ca GI-CONS/GI-SCRAP/GI-INV độc lập:

- P103, chart ZC03, grouping 9001.
- MAT-A03, class 3003, S 100.000.
- Tồn đầu 100 EA/value 10.000.000 đã có bằng fixture hợp lệ.
- Không price changes/tax/FX hoặc giao dịch khác.
- Own stock unrestricted và đủ điều kiện cho action.
- Cost object được map hợp lệ khi cần.
- Không dùng initial balance posting như một action lặp trong mỗi case.

### 9.2. GI-CONS: xuất dùng 5 EA cho cost center

Trong movement/context tương ứng, fixture dùng GBB/VBR.

~~~text
Value =5 × 100.000 = 500.000.

Nợ 610300 / GBB-VBR:500.000, cost centerCC-AD03
    Có 150300 / BSX:500.000
~~~

Sau giao dịch:95 EA/value 9.500.000. Chi phí 500.000 thuộc đúng cost center.

Thiếu cost center hoặc account master/field status sai có thể làm posting lỗi dù account lookup đã trả 610300. Không đổi sang 619300 để tránh yêu cầu CO.

### 9.3. GI-SCRAP: hủy 2 EA

Trong movement/context scrapping phù hợp, fixture dùng GBB/VNG.

~~~text
Nợ 619300 / GBB-VNG:200.000
    Có 150300 / BSX:200.000
~~~

Sau giao dịch riêng này:98 EA/value 9.800.000. Chưa có GI-CONS trong nhánh.

Inventory account vẫn150300; offset account khác vì purpose/modifier. Nếu mapping consumption/scrap về cùng account do thiết kế doanh nghiệp thì cần đánh giá policy thật, không áp số account fixture như mặc định.

### 9.4. GI-INV: thiếu kiểm kê 3 EA

Dữ kiện thêm: có physical inventory process hợp lệ; counted 97 so book 100, chênh thiếu 3 EA. Không phải lệnh post manual để ép balance.

Expected theo fixture:

~~~text
Nợ 619310 / GBB-INV:300.000
    Có 150300 / BSX:300.000
~~~

Sau posting difference:97 EA/value 9.700.000. Giữ count/document/reference để chứng minh bản chất inventory difference.

Không dùng VBR để gọi thiếu kiểm kê là tiêu dùng cost center. Cùng giảm stock không có nghĩa cùng expense classification.

### 9.5. GI-B: cùng VBR, class khác

Nhánh độc lập:

- MAT-B03/class 3013/S 200.000.
- P103/grouping 9001.
- Xuất 5 EA cho cost center, đủ stock.

Expected:

~~~text
Nợ 610310 / GBB-VBR:1.000.000
    Có 150310 / BSX:1.000.000
~~~

Giữ modifier nhưng class đổi, cả stock và consumption accounts đổi theo mapping fixture. Không sửa movement chỉ vì muốn consumption của class 3013 vào 610300.

### 9.6. Initial stock khác receipt PO

Nếu mở rộng initial entry, fixture GBB/BSA3003/group 9001 trỏ 399300. Điều này không biến initial entry thành GR theo PO có WRX.

Bài chính không yêu cầu dùng initial entry để sửa stock thiếu, che giao dịch lỗi hoặc thay hàng mua chưa có PO. Một migration/initial balance có kiểm soát phải có opening data, approvals và reconciliation riêng.

## 10. Nhánh thiếu tổ hợp: chẩn đoán trước khi maintain

### 10.1. MISSING-GROUP

Dữ kiện độc lập:

- P303/grouping 9002/chart ZC03.
- MAT-A03/class 3003.
- Nghiệp vụ scrapping cần GBB/VNG.
- Bảng fixture chưa có row GBB/9002/VNG/3003.

Expected kiểm là phát hiện thiếu tổ hợp tương ứng, chưa hoàn tất một posting hợp lệ bằng cách tự mượn row 9001.

Nếu công cụ báo “account determination ... not possible”, ghi nguyên văn và phân rã các thành phần theo rules. Trong Public Cloud, SAP có KBA về thiếu cấu hình gây M8147 và configuration activity liên quan; tên/activity khả dụng cần đối chiếu đúng môi trường. [KBA 3495311 — How to solve error M8147](https://userapps.support.sap.com/sap/support/knowledge/en/3495311).

Không coi mọi M8147 chỉ cần thêm một row bất kỳ. Trước hết phải xác nhận context/keys đang tìm có đúng nghiệp vụ không.

### 10.2. Thiếu mapping hay sai đầu vào?

Hai hướng khác nhau:

~~~text
A. Giao dịch đúng + tổ hợp hợp lệ cần dùng + mapping chưa có:
owner thiết kế/maintain mapping đúng, rồi thử lại.

B. Giao dịch sai material/class/grouping/modifier:
sửa nguồn hoặc thiết kế nghiệp vụ đúng;
không maintain thêm mapping để hợp thức hóa đầu vào sai.
~~~

Ví dụ P303 bị gán nhầm grouping 9002 trong khi design đã duyệt phải là 9001. Thêm row 9002 có thể làm hết lỗi nhưng vẫn để tổ chức sai. Cần giữ evidence assignment và quyết định của owner.

### 10.3. Không đổi valuation class để né lỗi

Một class 3003 missing mapping không phải lý do đổi material thành 3013 chỉ vì 3013 có account. Class phải phản ánh chính sách master/valuation; changing class có prerequisites và có thể bị hạn chế khi có stock/documents.

Cấu hình account sửa đúng cho future postings không tự chuyển các postings cũ. Nếu lịch sử đã vào sai account, cần correction/reclassification theo quy trình MM–FI được phê duyệt, giữ references và tránh direct database update.
## 11. Cách đọc và thay đổi cấu hình có kiểm soát

### 11.1. Công cụ khác nhau theo deployment

Trong hệ thống SAP GUI/on-premise/private phù hợp, có thể gặp Configure Automatic Postings/OBYC cùng các hoạt động liên quan valuation control, grouping và movement account grouping. Public Cloud dùng configuration environment và activity được cung cấp, không mặc định cho truy cập toàn bộ transaction GUI.

Trước thực hành, ghi:

~~~text
Product/deployment/release:
System/client:
Configuration environment/app/activity:
Chart of accounts:
Transaction key cần đọc:
Rules hiện tại:
Owner MM/FI của mapping:
Quyền read/change:
Transport hoặc cơ chế triển khai:
Môi trường test và dữ liệu thử:
~~~

Không mở một transaction tương tự tên ở sản phẩm khác rồi coi kết quả áp cho MM Inventory Management. Account determination trong Product Lifecycle Costing, SD revenue hoặc actual costing có thể là cơ chế/phạm vi khác.

### 11.2. Đọc rules trước accounts

Trình tự:

1. Chốt business process và các posting transactions cần kiểm.
2. Chọn đúng chart/key.
3. Đọc chiều nào key dùng hoặc không dùng.
4. Truy nguồn từng chiều từ tổ chức/master/movement context.
5. Đọc mapping accounts cho tổ hợp thực tế.
6. Kiểm debit/credit distinction và account master.
7. So expected với accounting document trong test.

Nếu rule GBB dùng modifier mà account table đang nhìn bị ẩn cột đó do filter/layout, không bỏ qua chiều. Nếu rule WRX không dùng class, không gán class vào lookup chỉ vì BSX bên cạnh có class.

### 11.3. Thay rules có phạm vi lớn hơn thêm một account row

Bật/tắt một chiều có thể đổi cách các tổ hợp được phân biệt. Đó không phải thao tác trang trí màn hình.

Ví dụ, WRX đang không phân biệt valuation class. Nếu đổi sang phân biệt class:

- Cần xác định những classes nào có thể phát sinh trong scope.
- Mapping phải đầy đủ cho các classes/nhóm liên quan.
- Phân tích tác động tới GR/IR và các quy trình đang dùng.
- Kiểm cả giao dịch mới và các correction/reversal/IR dự kiến.
- Có kế hoạch triển khai và theo dõi.

Không bật một chiều chỉ để maintain thêm một dòng cho ca lỗi rồi bỏ các tổ hợp khác. Cũng không tắt valuation class để “mọi material cùng tìm thấy account” nếu thiết kế cần tách inventory.

### 11.4. Mẫu yêu cầu mapping cụ thể

~~~text
Lý do nghiệp vụ:
Phạm vi company/plant/valuation area:
Chart:
Transaction key:
Rules áp dụng:
Valuation grouping:
General modifier:
Valuation class:
Debit/credit account:
Nguồn derivation từng field:
G/L master và CO requirements:
Các process bị ảnh hưởng:
Expected posting ví dụ:
Test dương/âm:
Transport/deployment reference:
Owner và quyết định:
~~~

Một yêu cầu “thêm account cho movement 201” chưa đủ. Movement đó có thể liên quan nhiều classes, plants, special stock và source contexts; cần tổ hợp mà thực tế posting tìm.

### 11.5. Tách quyền cấu hình và post nghiệp vụ

Role lab gợi ý:

| Nhãn | Nhiệm vụ |
|---|---|
| MM-CFG03 | Đọc/đề nghị cấu hình MM liên quan |
| FI-CFG03 | Xác nhận account/master và cách phân loại FI |
| MD-03 | Kiểm material class, price control và tổ chức |
| BUY-03 | Tạo/đọc PO thử |
| WH-03 | Post movement thử trong quyền được giao |
| AP-03 | Post/đọc invoice thử |
| CTRL-03 | Đối chiếu cost object và balances |
| AUD-03 | Đọc evidence/configuration changes theo scope |

Các nhãn không phải accounts đã có. Không dùng config user để chứng minh warehouse user đủ quyền post. Không cấp toàn quyền chỉ vì ca đang bị authorization error.

### 11.6. Triển khai và hồi quy theo phạm vi ảnh hưởng

Một mapping mới có thể ảnh hưởng nhiều plants cùng grouping và nhiều materials cùng class. Ghi tập affected combinations; không kiểm duy nhất material phát hiện lỗi rồi kết luận toàn cấu hình ổn.

Các nhóm kiểm cần cân nhắc:

- Key/chiều vừa thay.
- Plants cùng grouping và plants khác grouping.
- Class vừa thay và class lân cận cần giữ khác.
- Debit và credit nếu có account riêng.
- Goods receipt, invoice, goods issue/correction liên quan.
- Special stock/split valuation nếu nằm trong phạm vi được thiết kế.
- Account master/company-code extension.
- Giao dịch đang pending/lỗi cần retry.

Hồi quy theo ảnh hưởng thực tế. Không bắt buộc chạy mọi process SAP cho một row đơn giản, nhưng không bỏ các tổ hợp trực tiếp dùng cùng mapping.

### 11.7. Thay đổi mapping không viết lại lịch sử

Nếu mapping 150300 đổi sang 150350 từ thời điểm triển khai:

- Document cũ vẫn phải truy được account đã post.
- Future documents có thể dùng mapping mới theo transaction/configuration thực tế.
- Reversal/correction cần kiểm behavior của action và references; không đoán từ mapping hiện tại.
- Báo cáo phải phân biệt history account và current mapping.

Không sửa export để làm postings cũ trông như đã dùng account mới. Nếu cần reclassification, giữ kế hoạch và chứng từ riêng do FI/MM owner xác nhận.

## 12. Simulation, trace và posting test

### 12.1. Simulation là một lớp bằng chứng

Công cụ simulation/account assignment analysis có thể giúp truy tổ hợp và account trước khi thực hiện giao dịch. Trong một số hệ thống có OMWB hoặc công cụ tương ứng; chỉ dùng nếu sản phẩm và quyền hỗ trợ.

Ghi input đầy đủ:

~~~text
Material:
Plant/valuation area:
Movement/business transaction:
Special stock:
Valuation type:
Quantity/value update context:
Reference và account assignment nếu công cụ hỗ trợ:
Chart/grouping/class/modifier được công cụ suy ra:
Accounts và messages:
~~~

Simulation không tự chứng minh user thật có đủ quyền, kỳ mở, cost object hợp lệ hoặc accounting document đã được tạo.

### 12.2. Giới hạn scenario phải được biết

SAP có KBA nêu simulation OMWB cho một số special stock E/Q có thể lấy default valuation class thay vì class riêng của special stock trong phạm vi được mô tả. Vì vậy, đối chiếu context và limitations trước khi dùng simulation làm bằng chứng cuối. [KBA 2321334 — OMWB Simulation for Movement Types 101 E and 101 Q Uses Default Valuation Class](https://userapps.support.sap.com/sap/support/knowledge/en/2321334).

KBA này không nói mọi simulation đều sai. Nó nhắc người kiểm ghi rõ công cụ đã mô phỏng được những gì và cần posting test/supported analysis nào bổ sung.

Không lấy simulation own stock của MAT-A03 để nghiệm thu split valuation hoặc consignment chưa có fixture.

### 12.3. Posting test trong sandbox

Một vòng meaningful test:

1. Đọc master/stock/price và mapping trước.
2. Ghi expected quantity/value/account/cost object.
3. Post bằng role nghiệp vụ trong môi trường thử.
4. Lưu material document và accounting references.
5. Đọc FI lines: account, debit/credit, amount, currency, assignment.
6. Đọc stock quantity/value và các clearing balances.
7. So với source/configuration trace.
8. Ghi PASS/FAIL/BLOCKED và nguyên nhân.

Không tự post trên production hoặc tạo migration receipt để lấy stock thử. Dữ liệu thử phải được chuẩn bị theo phạm vi được giao.

Nếu posting không thành công, đọc cả trạng thái thật sau action. Một lỗi timeout không đủ để kết luận chưa có document; kiểm references trước khi retry tránh trùng.

### 12.4. Account trace không phải chỉ nhìn tên account

Tên G/L có thể giống nhau hoặc viết tắt không phản ánh đủ mục đích. Kiểm số account/chart/company và master attributes, không chỉ description.

Một line invoice có supplier/reconciliation account không tự mang transaction key hiển thị ở cùng mức. Dùng nguồn analysis/reference được hỗ trợ; không bịa key cho mọi line chỉ để bảng trace đủ cột.

Mẫu line trace:

| Source | Posting purpose | Key dự kiến | Dimension values | Expected G/L | Actual G/L | Amount/sign | Assignment |
|---|---|---|---|---|---|---|---|
| GR-S |Inventory |BSX |ZC03/9001/3003 |150300 |Điền khi chạy |Dr 1.000.000 |Theo source |
| GR-S |GR/IR |WRX |ZC03, chiều khác không dùng |190300 |Điền khi chạy |Cr 1.100.000 |PO/item ref |
| GR-S |Price difference |PRD |ZC03/9001/3003/debit |620300 |Điền khi chạy |Dr 100.000 |Theo thiết kế |

“Key dự kiến” cần xác nhận bằng posting logic/analysis thực tế khi có. Một số user-facing exports không có cột key; giữ mapping evidence riêng thay vì tự coi cột tự thêm là dữ liệu SAP gốc.

## 13. Truy lỗi theo tổ hợp thực tế

### 13.1. Đọc thông báo theo ý nghĩa từng phần

Một thông báo account determination có thể liệt kê chart/key/grouping/modifier/class. Thứ tự/format phải đọc theo message thật và context.

Ví dụ fixture để phân tích, không phải nguyên văn message chuẩn:

~~~text
ZC03 / GBB /9002 /VNG /3003
~~~

Diễn giải:

- Chart ZC03 lấy từ companyC103.
- Key GBB là offset inventory của nghiệp vụ đang xét.
- Grouping 9002 lấy từ valuation area P303.
- ModifierVNG từ scrapping context.
- Class 3003 từ valuation data của MAT-A03 tại area/type liên quan.

Sau đó đối chiếu rules có thực sự dùng từng chiều và mapping có row đúng không. Không đoán một chuỗi số cuối luôn là G/L; có thể đó là valuation class.

### 13.2. Cây quyết định ngắn

~~~text
Có accounting-relevant transaction đúng nghiệp vụ không?
  Không -> kiểm movement/source/update/ownership trước.
  Có ->
    Các dimensions thực tế có đúng master/organization không?
      Không -> sửa nguồn theo owner; giữ evidence.
      Có ->
        Rules đúng thiết kế và tổ hợp đã maintain chưa?
          Chưa -> thiết kế/maintain mapping được phép rồi test.
          Rồi ->
            Account master/CO/period/authorization có hợp lệ không?
              Không -> sửa đúng lớp.
              Có -> kiểm enhancement, source status và support diagnostics.
~~~

Cây là hướng phân loại, không thay quy trình hỗ trợ SAP của tổ chức. Không dùng debugger/direct update để bỏ validation.

### 13.3. Bảng triage

| Triệu chứng | Kiểm trước | Tránh kết luận vội |
|---|---|---|
| Account not found | Tổ hợp key/chart/rules và source dimensions | Thêm một row bất kỳ để hết lỗi |
| Tìm account class 3013 nhưng material lẽ ra 3003 | Accounting data đúng valuation area/type | Đổi mapping 3013 để phục vụ master sai |
| Plant khác account ngoài ý định | Grouping assignment, chart và class thực tế | Mọi plant cùng company phải giống account |
| Scrap vào consumption account | Modifier/context và GBB row | Số tiền đúng nên đạt |
| GR S không có PRD khi price khác | Price control, price unit/source, amount logic | PRD mapping chắc chắn sai |
| PRD credit vào expense debit account | Debit/credit rules và row tương ứng | PRD luôn là expense |
| Invoice có supplier account sai | Supplier/BP reconciliation data | Sửa WRX thành supplier account |
| G/L đúng nhưng thiếu cost center | Account assignment/CO requirement/field status | Đổi sang G/L không liên quan để post |
| G/L tồn tại nhưng post bị khóa | Company-code extension/block/period/user quyền | Account lookup thất bại |
| Split type chọn account bất ngờ | Valuation type và class của partial stock | Chỉ đọc header class |
| Simulation đúng, posting sai | Inputs/context khác, limitations, enhancements | Bỏ chứng từ thật vì simulation đẹp |
| Thay mapping nhưng report cũ chưa đổi | Historical posting vs current mapping | Sửa lại account trong export |
| GR/IR không về 0 | Cùng quantity/value/cutoff, reversal/timing | WRX luôn phải 0 sau mọi invoice |
| Chênh stock value nhưng account đúng | Valuation/price control/coverage và source amount | Thêm mapping mới |
| Một transaction có nhiều lines | Key nào thực sự phát sinh, tax/local postings | Mọi movement chỉ được 2 lines |
| Report expense bị nhân | Join grain material/FI/history và source keys | Sửa posting để khớp report lỗi |

GR/IR về 0 trong GR→IR của case là do đúng scope 10 EA và assumptions đã nêu. Partial receipt/invoice hoặc correction khác kỳ cần bridge riêng; không dùng account determination để ép mọi số dư WRX luôn 0.

### 13.4. Trường hợp lỗi không tạo document

Nếu posting bị chặn trước commit:

- Ghi input/message/time/user.
- Đọc lại quantity/value và source history.
- Xác nhận có/không document mới thay vì suy từ UI.
- Giữ mapping trước correction.
- Sau correction, thử lại clone hoặc source phù hợp, ghi reference mới.

Không ghi “reversal thành công” cho một posting chưa từng tồn tại. Không tạo FI journal cân tay cho giao dịch MM bị lỗi rồi để MM chạy lại mà không có kế hoạch tránh trùng.

### 13.5. Sai account đã post khác thiếu account chưa post

Với sai account đã post, cần đánh giá:

~~~text
Business event có đúng không?
Quantity/value có đúng không?
Chỉ mapping sai hay source master sai?
Có follow-on invoice/issue/settlement không?
Kỳ gốc và kỳ correction?
Supported reversal/correction process?
Tác động stock, CO và reconciliation?
Owner MM–FI và references?
~~~

Không tự dùng một manual journal làm mọi lỗi biến mất. Nếu manual reclassification là phương án được phê duyệt, phải giữ reference tới source và hiểu nó có/không cập nhật subledger/material valuation. Không sửa database để thay account của document đã post.

## 14. Bộ bằng chứng và đối chiếu

### 14.1. Khóa dữ liệu cần giữ

| Đối tượng | Khóa/phạm vi |
|---|---|
| Tổ chức | Company, chart, plant/valuation area, grouping |
| Material valuation | Material, area, valuation type, class, price control/price |
| Movement/source | Material document/year/item, movement, special stock, PO/item |
| FI | Company/fiscal year/document/line, account, amount/currency, debit/credit |
| Configuration | Key, rules, dimension tuple, account, change/transport context |
| CO | Cost center/order/WBS và các derivations trong scope |
| Cutoff | Posting date, entry timestamp, extraction time/timezone |
| Correction | Original/reversal/adjustment references và trạng thái |

Số document đơn lẻ có thể không đủ giữa các years/company codes. Giữ composite reference để tránh nối sai.

### 14.2. Gói evidence của AD03

| Nhãn học tập | Nội dung |
|---|---|
| E-ORG | Assignment company/chart/valuation area/grouping |
| E-MASTER | Class, price control, price unit, accounting data đúng area/type |
| E-RULE | Rules của từng transaction key |
| E-MAP | Mapping accounts cho tuple cần dùng |
| E-GL | G/L master/company-code validity và requirements |
| E-SOURCE | PO/invoice/movement inputs và stock đầu |
| E-SIM | Simulation/analysis nếu có, kèm scope/limitations |
| E-POST | Material/FI document và line readback |
| E-RECON | Quantity/value/GRIR/PRD/cost object checkpoints |
| E-CHANGE | Cấu hình/master trước/sau nếu có correction |
| E-RESULT | Expected/actual, kết luận và owner |

Các E-* là nhãn tổ chức hồ sơ, không phải SAP object types. Không yêu cầu một ảnh chụp duy nhất chứa toàn bộ.

### 14.3. Báo cáo không được nhân amount theo history join

Một PO item có thể có nhiều GR/IR/reversal; một FI document có nhiều lines; material có nhiều valuation areas/types. Nối chỉ bằng material hoặc PO rồi cộng sẽ dễ nhân amount.

Nguyên tắc:

1. Chọn grain source item hoặc accounting line phù hợp.
2. Giữ document/year/company và item.
3. Tách gross event history với net balances.
4. Tổng hợp đúng grain trước khi nối.
5. Giữ currency/UoM và cutoff.
6. Không cộng cùng amount ở material view và FI view hai lần.

Ví dụ GR-S inventory 1.000.000 và GR/IR 1.100.000 không phải tổng “inventory cost”2.100.000. Đó là hai bên/loại dòng khác nhau; PRD 100.000 giải thích khác biệt.

### 14.4. Mẫu reconciliation case GR→IR

~~~text
Scope: GR-S nối IR-S, P103/MAT-A03,10 EA.

Source PO:
10 EA × 110.000 = 1.100.000.

GR:
Inventory Dr 1.000.000 ->150300.
PRD Dr 100.000 ->620300.
WRX Cr 1.100.000 ->190300.

IR:
WRX Dr 1.100.000 ->190300.
PRD Dr 20.000 ->620300.
AP Cr 1.120.000 ->supplier/recon master.

Cuối:
Stock 10 EA/value 1.000.000.
PRD Dr 120.000.
WRX net 0.
AP Cr 1.120.000 trước payment.
~~~

Nếu field “PRD lũy kế” trong report đã gồm cả GR và IR, không cộng tiếp 100.000 và 20.000 lần nữa. Nếu reversal đã nằm trong net, không trừ lại.

### 14.5. Tiêu chí evidence đủ cho account determination

Đủ chứng minh khi nối được:

~~~text
Business purpose đúng
-> transaction context đúng
-> key và rules đúng
-> source dimensions đúng
-> mapping đúng
-> actual G/L/sign/amount/assignment đúng
-> balances và references nhất quán.
~~~

Chỉ có screenshot OBYC không chứng minh một giao dịch đã dùng row đó. Chỉ có FI account đúng cũng chưa giải thích được source lookup nếu bị enhancement/manual account assignment tác động. Khi có customization, giữ scope và actual behavior.
## 15. Ma trận kiểm thử đề xuất

Đây là **kế hoạch kiểm**, không phải kết quả đã chạy trên SAP. Mỗi nhánh dùng baseline độc lập, trừ IR-S được chỉ rõ nối GR-S. Map tài khoản và tổ chức thử trước khi thực hiện.

| ID | Tình huống | Expected trọng tâm | Evidence |
|---|---|---|---|
| T01 | Đọc C103/P103 | Chart ZC03, valuation area P103, grouping 9001 | E-ORG |
| T02 | Đọc MAT-A03 tại P103 | Class 3003, S 100.000/1 EA | E-MASTER |
| T03 | Đọc rules BSX/WRX/GBB/PRD | Đúng những chiều đã chốt, không ép mọi key dùng tất cả | E-RULE |
| T04 | GR-S 10 EA PO 110.000 | BSX 150300 Dr1m; PRD 620300 Dr100k; WRX 190300 Cr1,1m | E-SOURCE, E-POST |
| T05 | IR-S 10 EA invoice 112.000 | WRX Dr 1,1m; PRD Dr 20k; AP 1,12m | E-POST, supplier master |
| T06 | Đối chiếu GR→IR | Inventory 1m, PRD 120k, WRX 0, AP 1,12m | E-RECON |
| T07 | GR-LOW PO 90.000 với S100.000 | PRD credit 100k vào 720300 | Debit/credit rule, FI |
| T08 | GR-V tồn đầu 0, PO 110.000 | Inventory 1,1m vào 150300; không PRD 100k của GR-S | Valuation và FI |
| T09 | CLASS MAT-B03/class 3013 | BSX 150310; WRX vẫn190300 | Class và rules |
| T10 | SAME-GROUP P203 | Cùng tuple dùng cùng account như P103 | E-ORG, E-POST |
| T11 | OTHER-GROUP P303 | BSX 150320; WRX 190300 do rule fixture | Rules/tuple/FI |
| T12 | OTHER-CHART P403 | BSX 151300, WRX 191300 | Chart và mapping |
| T13 | GI-CONS 5 EA | GBB/VBR 610300 Dr500k, BSX 150300 Cr500k | Movement/context/CO |
| T14 | GI-SCRAP 2 EA | GBB/VNG 619300 Dr200k, BSXCr200k | Scrap source/reference |
| T15 | GI-INV thiếu 3 EA | GBB/INV 619310 Dr300k, BSXCr300k | PI process và FI |
| T16 | GI-B class 3013,5 EA | GBB/VBR 610310 và BSX 150310,1m | Class/modifier/FI |
| T17 | Missing GBB/9002/VNG/3003 | Phát hiện tổ hợp thiếu, không tự mượn row 9001 | Message/readback |
| T18 | Grouping master bị gán sai | Sửa đúng assignment theo design, không thêm row để che nguồn sai | Before/after |
| T19 | Class không được phép bởi reference | Phát hiện master constraint, không ép account mapping | Type/reference/class |
| T20 | Hai classes được phép, user chọn sai | Phát hiện allowed khác correct; sửa theo master policy | E-MASTER |
| T21 | Split INT/EXT chuẩn bị riêng | Dùng class/type đúng partial stock, không chỉ header | Type data, FI |
| T22 | Special stock mở rộng | Có fixture/key/valuation riêng; không reuse own-stock expected mù quáng | Context/source |
| T23 | Mapping tìm được nhưng G/L chưa mở company | Ghi đúng lỗi master, chưa đánh post PASS | E-GL, message |
| T24 | G/L đúng nhưng thiếu CO object | Phát hiện assignment/field requirement; không đổi account để né | CO/source |
| T25 | Rule dimensions thay đổi trong clone | Có mapping đầy đủ và hồi quy đúng phạm vi | Rules/change/test set |
| T26 | Simulation và posting context khác | Nhận diện khác biệt, không lấy simulation thay chứng từ | E-SIM, E-POST |
| T27 | Reversal/correction | Reference/sign/amount/account đúng theo action hỗ trợ; giữ gốc | E-POST/history |
| T28 | Retry sau lỗi timeout | Đọc trạng thái/document trước; không post trùng | Request/reference |
| T29 | Report join nhiều FI/history rows | Amount không bị nhân, giữ grain/currency/cutoff | Keys/totals |
| T30 | Thay mapping cho future postings | History cũ giữ account đã post, future theo thiết kế mới | E-CHANGE, FI dates |
| T31 | Price unit 10 EA | Chuẩn hóa đúng amount, không nhầm giá mỗiEA | Source units/value |
| T32 | Supplier account sai | Chẩn đoán supplier/FI master, không sửa WRX thành AP | BP/FI và source |
| T33 | User warehouse thiếu quyền | Không bypass bằng config/admin user để chứng minh quyền nghiệp vụ | Actor/result |
| T34 | Giao dịch chỉ đổi lượng không valuation | Không tạo FI document giả để đủ evidence | Update/context/readback |

Các ký hiệu 1m/100k trong ma trận là cách viết gọn tương ứng 1.000.000/100.000 VND; bảng chi tiết từng nhánh là nguồn expected đầy đủ. Khi ghi actual trong biên bản, dùng số và currency cụ thể để tránh hiểu nhầm.

T21/T22/T25/T27 cần fixture bổ sung đã được xác nhận trước khi chạy. Nếu chưa chuẩn bị thì ghi BLOCKED hoặc NOT RUN, không đánh PASS bằng một ca stock thường gần giống.

## 16. Bài tập độc lập và phần tự đối chiếu

### 16.1. Quy ước

Mỗi câu độc lập, không cộng dồn stock/documents. Dùng mapping AD03, VND, EA, không tax/FX/freight/payment hoặc giao dịch khác.

Trừ khi nói khác:

- Plant P103/chart ZC03/grouping 9001.
- MAT-A03/class 3003/S 100.000 cho 1 EA.
- PO stock không account assignment.
- Tồn và kỳ đủ điều kiện thực hiện action được giao.
- Supplier payable từ master FI, không tìm bằng WRX.
- Khi cần bắt đầu 0 stock, đề nói rõ.
- Nêu cả account, debit/credit và amount, không chỉ tên transaction.

### 16.2. Đề bài

**A — GR rồi IR.** Tồn đầu 0. Nhận 8 EA theo PO 110.000/EA, standard 100.000. Sau đó invoice đủ 8 EA ở112.000. Tính bút toán GR, IR và balances inventory/PRD/WRX/AP sau IR. Đây là một chuỗi có chủ đích.

**B — Hai mục đích xuất kho.** Có đủ own stock MAT-A03. Trong hai clone riêng, xuất 6 EA cho cost center và scrap 6 EA. Cùng credit inventory account nào? Offset accounts nào và amount bao nhiêu? Có thể dùng cùng movement/context để đại diện cả hai mục đích không?

**C — Đổi plant.** Receipt 10 EA giá 100.000, S 100.000 ở ba clone P103/P203/P303. Class đều 3003. Tài khoản BSX/WRX của mỗi clone là gì? Vì sao WRX không đổi theo grouping trong fixture?

**D — Chart khác.** Receipt 10 EA MAT-A03 ở P403, giá và standard 100.000. Người kiểm lấy row ZC03/9001/3003 vì grouping giống P103. Hãy chọn đúng G/L và nêu nguồn chart.

**E — PRD credit.** Nhận 10 EA với PO 90.000, material vẫn S100.000. Tính BSX, WRX và PRD; dùng account nào cho PRD credit? Nếu report luôn gán 620300 cho mọi PRD thì sai ở đâu?

**F — Split valuation.** Nhánh riêng MAT-X03 có typeINT/class 3003/S 100.000 và typeEXT/class 3013/S 200.000. Nhận 4 EAINT ở100.000 và 2 EAEXT ở200.000, không difference. Tính inventory theo account và WRX tổng. Có đủ căn cứ chỉ đọc class của valuation header để chọn cả hai không?

**G — Thiếu tổ hợp.** Scrapping MAT-A03 tại P303 cần GBB/9002/VNG/3003, nhưng bảng chỉ cóVNG/9001/3003. Một người đề nghị đổi class sang 3013 hoặc dùng account consumption610320. Có nên làm ngay không? Cần chốt dữ liệu/design và evidence gì?

**H — Price unit.** Tồn đầu 0,8 EA MAT-A03 S 100.000. Giá PO 1.100.000 VND cho 10 EA. Tính giá mỗiEA, receipt value, inventory value và PRD. Nếu đọc 1.100.000 là giá mỗiEA, sai số thuộc mapping hay lượng/giá trị đầu vào?

**I — Đếm dòng báo cáo.** Một GR inventory line 800.000 có 2 records output và 3 history joins không liên quan. Report tạo 6 dòng cùng inventory amount 800.000 rồi cộng 4.800.000. Chứng từ FI thật chỉ có một inventory line 800.000. Có cần sửa BSX mapping không? Cần kiểm grain/key nào?

### 16.3. Tự đối chiếu

Dừng tại đây nếu muốn tự tính trước.

**A — GR:**

~~~text
Nợ 150300 / BSX:800.000
Nợ 620300 / PRD:80.000
    Có 190300 / WRX:880.000
~~~

**A — IR:**

~~~text
Nợ 190300 / WRX:880.000
Nợ 620300 / PRD:16.000
    Có supplier AP:896.000
~~~

Sau chuỗi A:

~~~text
Stock 8 EA/value 800.000.
PRD debit 96.000.
WRX net 0.
AP credit 896.000 trước payment.
~~~

Không cộng WRX credit 880.000 gốc vào AP 896.000 để tính liability sau clearing.

| Câu | Checkpoint |
|---|---|
| B |Value 600.000 mỗi clone; credit BSX 150300; consumption debit 610300/VBR, scrap debit 619300/VNG. Chọn đúng business context; không đổi tên chứng từ để giả hai mục đích. |
| C |P103/P203:BSX 150300;P303:BSX 150320. Cả ba WRX 190300 vì fixture không dùng grouping/class cho WRX. |
| D |P403→C203→chart ZD03; BSX 151300 và WRX 191300, mỗi bên 1.000.000. |
| E |BSX debit 1.000.000; WRX credit 900.000; PRD credit 100.000 vào 720300. Report phải xét debit/credit rule của PRD. |
| F |INT:inventory 150300 debit 400.000;EXT:inventory 150310 debit 400.000; WRX 190300 credit tổng 800.000. Đọc accounting data từng valuation type. |
| G |Không tự đổi class/chi phí để né lỗi. Xác nhận tổ chức, context, rules và policy mapping; nếu tuple hợp lệ thiếu row, owner maintain account đúng rồi test. |
| H |PO 110.000/EA; receipt 880.000; inventory 800.000; PRD debit 80.000. Nhầm price unit là lỗi amount/input, chưa đủ kết luận BSX/PRD mapping sai. |
| I |Không sửa mapping chỉ từ report lỗi. Kiểm accounting line key và các join output/history; amount đúng là 800.000 cho line, không 4.800.000. |

### 16.4. Viết một trace hoàn chỉnh

Chọn câuB consumption và điền:

~~~text
Business purpose:
Material/plant:
Company/chart:
Valuation area/grouping:
Class và nguồn:
Price control/price unit:
Movement/context và special stock:
Posting keys/transaction keys cần phân biệt:
GBB modifier và nguồn:
Rules dùng:
Tuple tìm inventory:
Tuple tìm offset:
Expected accounts/amount/sign:
Actual khi chạy:
Evidence:
~~~

Đáp án khái niệm: chart ZC03, grouping 9001, class 3003, own stock; BSX 150300 và GBB/VBR 610300; amount 600.000. FI posting key phải đọc theo chứng từ/cấu hình, không dùng chữ GBB làm posting key.

### 16.5. Câu hỏi giải thích

1. Vì sao đổi class có thể đổi BSX nhưng không đổi WRX?
2. Vì sao hai plants khác nhau có thể dùng cùng inventory account?
3. Vì sao cùng grouping code nhưng khác chart vẫn phải tra mapping khác?
4. Vì sao có account row nhưng posting vẫn có thể lỗi?
5. Vì sao đúng amount chưa đủ nghiệm thu account determination?
6. Vì sao standard price difference không được giải quyết chỉ bằng đổiG/L?
7. Vì sao class được phép chưa chắc là class đúng nghiệp vụ?
8. Vì sao change mapping hôm nay không viết lại FI document cũ?

Trả lời bằng source dimension, rules và chứng từ; chỉ kể tên transaction codes chưa đủ giải thích cơ chế.

## 17. Tiêu chí nghiệm thu và bàn giao

### 17.1. Điều kiện đạt

Một case account determination đủ bằng chứng khi:

1. Nghiệp vụ và movement/source context đúng phạm vi.
2. Chart, valuation area/grouping và material valuation data đúng.
3. Key/rules và các chiều dùng được xác định; không giả mọi chiều đều active.
4. Mapping accounts phù hợp business purpose và debit/credit distinction.
5. G/L master/company-code/CO requirements hợp lệ.
6. Actual posting có đúng account, amount, currency, sign và assignment.
7. Quantity/value/clearing balances khớp source và cutoff.
8. Không có posting trùng, sửa master để né lỗi hoặc manual journal không được giải thích.
9. Configuration/master changes có trace và phạm vi ảnh hưởng.
10. Phần chưa chạy hoặc ngoài scope được ghi đúng.

PASS của simulation không thay PASS của posting end-to-end. PASS của GR không tự bao phủ IR, consumption, scrap và reversal nếu chúng dùng keys/modifiers/conditions khác.

### 17.2. Trạng thái kết quả

- **PASS:** đủ preconditions, actual đạt expected và evidence truy được.
- **FAIL:** đủ điều kiện nhưng account/value/assignment/control không đạt.
- **BLOCKED:** thiếu điều kiện cần như master, kỳ, user hoặc mapping được quyết định chưa xong.
- **NOT RUN:** chưa thực hiện.

Nếu expected account chưa được FI owner xác nhận, không tự chọn một G/L “trông hợp lý” rồi đánhPASS. Vẫn có thể hoàn tất trace kỹ thuật và ghi rõ quyết định mapping còn thiếu.

### 17.3. Mẫu bàn giao

~~~text
Case/business process:
Environment/deployment/release:
Source documents:
Company/chart:
Plant/valuation area/grouping:
Material/type/class:
Price control/price unit/valuation type:
Movement/special stock/account assignment:

Key 1:
Rules/dimensions:
Expected/actual G/L:
Amount/sign/currency:
Cost object:

Key 2 và các keys khác:
...

Quantity/value/clearing checkpoints:
G/L master/CO requirements:
Configuration/master changes:
Original/correction references:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner và việc còn lại:
~~~

Buyer cung cấp PO/invoice context; kho cung cấp movement/stock evidence; master owner xác nhận class/price; MM–FI configuration owner xác nhận mapping; controlling xác nhận cost object và expense classification. Không để một screenshot tài khoản thay cho toàn chuỗi.

### 17.4. Câu tự kiểm trước khi kết luận

- Tôi đang nhìn transaction key hay posting key?
- Movement có đúng reference/special stock và value update không?
- Chart lấy từ company nào?
- Grouping lấy từ valuation area nào?
- Class là của đúng material/area/type chưa?
- Key này dùng những chiều nào và bỏ những chiều nào?
- Modifier phản ánh tiêu dùng, scrap hay inventory difference?
- Debit/credit có chọn account khác không?
- Có dòng supplier/tax đang bị giải thích nhầm bằng MM mapping không?
- Amount sai do valuation hay account thật sự sai?
- G/L/cost object/period có hợp lệ không?
- Evidence là current configuration hay historical posting?
- Report có nhân amount do join không?

## 18. Tài liệu tham khảo và giới hạn áp dụng

Tài liệu mô tả chức năng theo product/deployment/release trên từng trang. Các tổ hợp và số tài khoản AD03 là fixture học tập, không phải cấu hình chuẩn phải sao chép.

- [Setting Up Account Determination for Specific Transactions — SAP Learning](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/setting-up-account-determination-for-specific-transactions): transaction/event keys, value string và posting purposes.
- [Determining the Relevance of Company Codes and Valuation Areas — SAP Learning](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/determining-the-relevance-of-company-codes-and-valuation-areas): chart, valuation area và grouping.
- [Setting Up Account Determination — SAP Learning](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b): influencing factors trong Public Cloud.
- [Configuration for Product Master Data — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/f86dc2eb1f8b48c880a7607213104b27/12bab35139d44796a36d52717c4b1a48.html): account category reference, product/material type và classes.
- [Subdividing a Transaction with the Account Grouping Code — SAP Learning](https://learning.sap.com/courses/exploring-cross-functional-customizing-in-sap-s-4hana-cloud-private-edition/subdividing-a-transaction-with-the-account-grouping-code_b471cc3a-c757-43dd-b0f0-18294f8d7d37): general modifier và phân loại offset accounts.
- [Configuring Split Valuation — SAP Learning](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/configuring-split-valuation): valuation types, accounting data và partial stocks.
- [KBA 3495311 — How to solve error M8147](https://userapps.support.sap.com/sap/support/knowledge/en/3495311): ví dụ thiếu account determination configuration trong Public Cloud.
- [KBA 2321334 — OMWB Simulation for Movement Types 101 E and 101 Q Uses Default Valuation Class](https://userapps.support.sap.com/sap/support/knowledge/en/2321334): giới hạn simulation special stock trong phạm vi được mô tả.

Không suy một account đúng chỉ từ tài liệu tổng quát. Kết luận thực hành cần bộ dimensions thật, rules thật và accounting document readback của môi trường thử; bài chưa xác nhận đã post trên tenant nào.
