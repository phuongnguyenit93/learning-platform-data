# Phân biệt chi phí theo bản chất với đối tượng tiếp nhận chi phí

## 1. Mục tiêu và phạm vi

Một dòng chi phí cần trả lời ít nhất hai câu hỏi: **đã tiêu hao loại nguồn lực nào** và **đối tượng nào chịu chi phí đó**. “Tiền điện” trả lời câu hỏi thứ nhất; “kho vận” trả lời câu hỏi thứ hai. Ghi đúng tiền điện nhưng gán sang bộ phận khác vẫn làm báo cáo quản trị sai.

Sau bài học, người học cần:

- Tách G/L account/cost element khỏi cost center, order và WBS element.
- Giải thích quan hệ nhiều-nhiều giữa loại chi phí và đối tượng nhận.
- Nhận diện đối tượng nhận thực và đối tượng ghi thống kê.
- Đọc một dòng chứng từ để xác nhận cả bản chất, đối tượng, số tiền và nguồn.
- Phân biệt sửa sai tài khoản với sửa sai đối tượng.
- Đối chiếu báo cáo theo bản chất và theo đối tượng mà không cộng một khoản nhiều lần.

Bài nằm trong phạm vi SAP Functional: kiểm tra cấu hình và dữ liệu chủ, lần từ chứng từ nghiệp vụ đến bút toán FI/CO, rồi xác định sai lệch giữa các góc nhìn.

Không có dữ liệu thực hành riêng được cấp cho bài này. Ca CO02 dưới đây hoàn toàn giả định, tự chứa, chưa được thực thi trên SAP. Tên tài khoản và mã đối tượng chỉ phục vụ học tập. Người học phải xác nhận sản phẩm, edition, release và định danh thật của sandbox trước thao tác.

## 2. Hai trục thông tin độc lập

| Câu hỏi | Trục thông tin | Ví dụ |
| --- | --- | --- |
| Chi phí gì? | Bản chất/loại nguồn lực tiêu hao | Điện, dịch vụ ngoài, quảng cáo, sửa chữa |
| Ai hoặc việc gì chịu chi phí? | Đối tượng tiếp nhận theo thiết kế quản trị | Cost center kho, order chiến dịch, WBS công việc |
| Thuộc đơn vị kết quả nào? | Chiều tổ chức phân tích bổ sung | Profit center |
| Phát sinh từ đâu? | Nguồn chứng từ | Supplier invoice, goods issue, payroll, activity allocation |
| Bao nhiêu và khi nào? | Giá trị và thời gian | 6 triệu VND trong kỳ 06/2026 |

Một dòng minh họa:

```text
Bản chất: điện năng
G/L/cost element: ELEC
Đối tượng nhận thực: cost center CC-WH
Số tiền: 6.000.000 VND
Nguồn: hóa đơn điện đã ghi sổ
```

Ở đây, ELEC không phải cost center; CC-WH không phải tài khoản chi phí. Cả hai cùng mô tả một khoản 6 triệu, không tạo hai khoản chi phí riêng.

### 2.1. Một loại chi phí có thể thuộc nhiều đối tượng

Cùng điện năng có thể dùng ở văn phòng, kho và xưởng. Dùng một tài khoản điện không có nghĩa tất cả tiền điện phải gán vào một cost center duy nhất.

Nếu chứng từ điện 8 triệu được xác định gồm:

```text
CC-ADM: 2 triệu
CC-WH:  6 triệu
Tổng:   8 triệu
```

Bản chất vẫn là điện, còn trách nhiệm nhận được chia theo căn cứ đã chấp thuận.

### 2.2. Một đối tượng nhận nhiều loại chi phí

Cost center kho có thể nhận điện, sửa chữa và dịch vụ ngoài. Không cần lập một cost center “điện kho” chỉ để phân biệt tiền điện nếu nhu cầu đó đã được đáp ứng bằng tài khoản/cost element.

Ngược lại, không cần tạo riêng một tài khoản “điện kho A”, “điện kho B” cho mọi địa điểm nếu chart of accounts và chiều đối tượng đã phục vụ đủ nhu cầu. Việc thiết kế chi tiết phải dựa vào yêu cầu báo cáo và chính sách dữ liệu của doanh nghiệp.

### 2.3. Người trả tiền không nhất thiết là đối tượng nhận chi phí

Phòng kế toán xử lý invoice không có nghĩa phòng kế toán chịu mọi khoản chi phí. Supplier phát hành invoice cũng không phải cost center. Tài khoản ngân hàng chi tiền là đối ứng thanh toán, không trả lời đơn vị nào tiêu hao nguồn lực.

Ví dụ, kế toán trả hóa đơn sửa xe của kho: cần xác định bản chất sửa chữa và đối tượng chịu chi phí theo nghiệp vụ, không gán mặc định vào “kế toán” vì người ghi sổ thuộc bộ phận đó.

## 3. G/L account và cost element trong SAP

### 3.1. Phân loại bản chất chi phí

Trong SAP S/4HANA, cost element được biểu diễn qua G/L account trong chart of accounts và Universal Journal; không duy trì một master cost element tách biệt theo cách cũ. Tài khoản/cost element cho biết loại tiêu hao giá trị và luồng giá trị. [SAP Help — Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html)

Nếu đang dùng SAP ERP, phải kiểm tra mô hình master data đúng phiên bản. Không dùng hướng dẫn “tạo cost element riêng” của ERP như một bước bắt buộc cho mọi SAP S/4HANA. Cũng không suy rằng khái niệm cost element đã biến mất chỉ vì nó nằm trong G/L master.

Một phiếu kiểm tra bản chất cần ghi:

| Thuộc tính | Cần xác nhận |
| --- | --- |
| Chart of accounts | Đúng phạm vi doanh nghiệp |
| G/L account | Số và mô tả thực tế |
| Account type | Có phù hợp primary/secondary/nonoperating/balance sheet theo mục đích không |
| Cost element category | Có đúng nghiệp vụ được phép thực hiện không |
| Company code/controlling area | Các dữ liệu liên quan của tài khoản |
| Trạng thái/field control | Có cho phép và yêu cầu account assignment phù hợp không |
| Nguồn nghiệp vụ | Dữ kiện chứng minh chọn bản chất đó |

Không chọn tài khoản chỉ vì màn hình cho ghi. Một tài khoản nhận được bút toán có thể vẫn phân loại sai dịch vụ thành quảng cáo hoặc sửa chữa thành điện.

### 3.2. Primary costs và secondary costs

| Nhóm | Ý nghĩa chính | Ví dụ học tập |
| --- | --- | --- |
| Primary costs | Chi phí hoạt động được ghi từ nguồn ban đầu theo thiết kế | Invoice điện, lương, dịch vụ ngoài |
| Secondary costs | Luồng giá trị nội bộ trong phân bổ, hoạt động hoặc settlement | Activity allocation, assessment, internal settlement |

SAP S/4HANA dùng các account type tương ứng Primary Costs or Revenue và Secondary Costs cho các cost element. Cost element category xác định các loại giao dịch được sử dụng. [SAP Help — Cost Elements, Overhead Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/13b27f3ce6d44b6888c53244eaa4581d.html?locale=pt-BR&state=PRODUCTION&version=2608.500)

“Primary” không có nghĩa khoản đó chỉ được một bộ phận nhận. “Secondary” không có nghĩa đối tượng nhận là một bộ phận phụ. Đây là phân loại luồng chi phí, khác với receiver.

Không coi mọi giao dịch nội bộ đều bắt buộc đổi sang secondary cost account. Một số phương pháp giữ tài khoản ban đầu; cần đọc loại giao dịch đang dùng.

### 3.3. Không phải mọi dòng Nợ đều là chi phí CO

Một invoice có thể gồm:

- Dòng expense.
- Dòng inventory.
- Dòng asset.
- Dòng thuế.
- Dòng supplier đối ứng.

Không lấy toàn bộ amount invoice để yêu cầu một cost center cho mọi dòng. Việc mua hàng tồn kho hoặc mua tài sản có quy trình ghi nhận khác với chi phí tiêu dùng ngay.

Một cost center ghi trong dữ liệu của tài sản cũng không tự làm giá trị mua tài sản thành chi phí kỳ đó. Cần xác định bản chất dòng, tài khoản và thời điểm ghi nhận của nghiệp vụ.

Bài không hướng dẫn quyết định vốn hóa hoặc xử lý thuế. Ca CO02 giả định toàn bộ các khoản nêu rõ là chi phí kỳ, không có thuế hoặc tài sản.

## 4. Đối tượng tiếp nhận chi phí

### 4.1. Cost center

Cost center thể hiện phạm vi tổ chức nơi phát sinh và chịu trách nhiệm chi phí theo thiết kế. Nó có thể được chia theo chức năng, vị trí hoặc trách nhiệm quản lý; không nhất thiết trùng nguyên sơ đồ nhân sự.

SAP định nghĩa cost center là đơn vị tổ chức trong controlling area dùng để phân định nơi phát sinh và quản lý chi phí. [SAP Help — Cost Centers](https://help.sap.com/docs/SAP_ERP/b42281c1645049a4b07c0ab25ec8b899/a30ad553088f4308e10000000a174cb4.html)

Ví dụ:

- CC-ADM: hoạt động hành chính thường xuyên.
- CC-WH: hoạt động kho.
- CC-IT: dịch vụ CNTT nội bộ, nếu doanh nghiệp chọn cấu trúc đó.

Cost center không nói chi phí là điện, thuê ngoài hay sửa chữa. Phải đọc account/cost element cùng với nó.

### 4.2. Internal order

Internal order có thể dùng để theo dõi một công việc hoặc hoạt động cụ thể, chẳng hạn chiến dịch, sự kiện hoặc một nhiệm vụ cần thu thập chi phí riêng. Cần biết đó là real order hay statistical order trước khi diễn giải.

Một real order có thể là nơi thu thập chi phí rồi settlement theo thiết kế. Một statistical order dùng để theo dõi thông tin, không đóng vai trò receiver thực của cùng khoản.

SAP phân biệt real/statistical order và mô tả statistical order có thể ghi đồng thời với cost center nhận thực; statistical order không được settlement như real order. [SAP Learning — Using Overhead Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/using-overhead-orders)

Không chọn order chỉ vì muốn thêm một nhãn vào báo cáo mà không xác định vai trò của nó. Một quyết định real/statistical sai có thể làm thay đổi receiver thực tế.

### 4.3. WBS element và các cost object khác

WBS element có thể được dùng cho chi phí của một phần công việc trong cấu trúc dự án. Production order, maintenance/service order hoặc sales order item cũng có thể tham gia thu thập chi phí trong quy trình tương ứng.

Với mỗi loại, cần xác nhận:

- Đối tượng có được phép nhận loại posting đang thử không?
- Đang nhận thực hay thống kê?
- Trạng thái có cho phép posting không?
- Đúng company code/controlling area và thời gian không?
- Chi phí có đi tiếp bằng settlement hoặc quy trình khác không?

Không tự coi mọi WBS đều là chi phí hoạt động và mọi order đều là internal order. Ca CO02 dùng một WBS nhận chi phí kỳ theo giả định riêng; không mở rộng kết luận đó sang dự án đầu tư.

### 4.4. Profit center

Profit center là chiều tổ chức quan trọng cho phân tích kết quả. Tuy nhiên, trong account assignment CO đang xét, nó không thay thế nhu cầu có đối tượng nhận thực phù hợp.

SAP Learning phân biệt góc nhìn FI với CO: profit center là một account assignment ở FI nhưng có vai trò thống kê trong logic CO được trình bày. Khi chỉ điền profit center mà thiếu receiver thực cần thiết, chưa đủ để kết luận posting chi phí CO hợp lệ. [SAP Learning — Entering Primary Postings](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/entering-primary-postings)

Không gọi profit center là “chỉ để xem nên không cần kiểm tra”. Gán hoặc dẫn xuất sai profit center vẫn có thể làm báo cáo kết quả sai. Cần kiểm tra cả receiver thực và chiều tổ chức được suy ra.

## 5. Gán thực và gán thống kê

### 5.1. Hai vai trò khác nhau của cùng một số tiền

| Vai trò | Mục đích | Cách đọc khi cộng tổng |
| --- | --- | --- |
| Real/true account assignment | Đối tượng thực chịu chi phí cho luồng CO tương ứng | Đưa vào tổng chi phí thực của phạm vi |
| Statistical account assignment | Theo dõi cùng khoản từ một góc bổ sung | Không cộng thêm như một chi phí mới |

Ví dụ giả định:

```text
Invoice sửa chữa: 4 triệu
Cost center CC-WH: nhận thực 4 triệu
Statistical order ST-REPAIR: theo dõi thống kê 4 triệu
Chi phí kinh tế phát sinh: 4 triệu
```

Nếu cộng 4 triệu cost center với 4 triệu statistical order thành 8 triệu, người đọc đã cộng hai biểu diễn của một khoản.

SAP mô tả real posting có thể tiếp tục được phân bổ/settle, còn statistical posting dùng cho thông tin. Loại đối tượng và master data quyết định vai trò; cost center là trường hợp có thể nhận thực hoặc thống kê tùy tổ hợp account assignment. [SAP Help — Account Assignment Logic: Posting to Cost Center](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361878371.html)

### 5.2. Không nhìn số trường đã điền để đếm receiver thực

Một dòng có cost center và order không mặc định là chia đôi chi phí cho hai đối tượng.

Hai nhánh khác nhau:

| Tổ hợp minh họa | Receiver thực cần kiểm tra | Góc nhìn thống kê |
| --- | --- | --- |
| Cost center + statistical order | Cost center | Statistical order |
| Real order + cost center trong tổ hợp được hỗ trợ | Real order | Cost center |

Không áp bảng như một cách bỏ qua lỗi cấu hình. Phải xác nhận order master, logic account assignment, nguồn posting và kết quả line item.

Đối với một posting item CO thông thường trong phạm vi này, cần xác định một receiver thực phù hợp. Nếu invoice chia cho hai cost center, hệ thống cần biểu diễn các phần account assignment/line item tương ứng; không hiểu đó là hai receiver thực đầy đủ cùng nhận nguyên amount của một dòng.

### 5.3. Receiver thực không đồng nghĩa nhận cuối cùng mãi mãi

Real order có thể nhận chi phí ban đầu rồi settlement sang receiver khác. Cost center có thể nhận chi phí rồi phân bổ theo kỳ. Vì vậy, phải ghi mốc phân tích:

- Trước hay sau reposting.
- Trước hay sau allocation.
- Trước hay sau settlement.
- Gross debit, credit hay net.

Cùng một khoản có thể xuất hiện ở sender và receiver trong lịch sử luồng giá trị. Đừng cộng mọi debit của toàn chuỗi mà không xét credit và phạm vi.

Bài tập chính dừng trước allocation/settlement để tập trung vào phân biệt bản chất và đối tượng ban đầu.

## 6. Chọn tài khoản và đối tượng từ dữ liệu nguồn

### 6.1. Hai quyết định có căn cứ riêng

Đặc tả một dòng:

```text
Nghiệp vụ: thuê dịch vụ kiểm đếm cho kho
Bản chất: dịch vụ ngoài theo chart of accounts
Receiver: cost center kho theo phạm vi hưởng dịch vụ
Căn cứ: hợp đồng/biên bản và dữ liệu sử dụng
Amount/currency: theo chứng từ đã chấp nhận
```

Không chọn G/L “dịch vụ ngoài” rồi để default cost center bất kỳ. Cũng không biết đối tượng “kho” rồi ghi mọi thứ vào cùng một G/L.

Một ma trận phê duyệt có thể tách:

| Quyết định | Căn cứ | Người/đầu mối xác nhận theo quy trình |
| --- | --- | --- |
| Bản chất chi phí | Mô tả dịch vụ/hàng tiêu dùng, chính sách tài khoản | Kế toán chức năng |
| Receiver | Nơi sử dụng, nhiệm vụ hoặc dự án | Chủ chi phí/người yêu cầu |
| Tỷ lệ chia | Đo lường, định mức hoặc thỏa thuận đã duyệt | Người chịu trách nhiệm phân bổ |
| Khả năng posting | Master data, trạng thái, field control | Nhóm vận hành/cấu hình |
| Kết quả ghi sổ | Chứng từ và báo cáo | Kế toán/Controller kiểm tra |

Tên vai trò trong doanh nghiệp có thể khác. Điều quan trọng là một trường tự điền không thay căn cứ nghiệp vụ.

### 6.2. Nguồn tự động dẫn xuất vẫn cần kiểm chứng

Account hoặc receiver có thể đến từ:

- Dữ liệu nguồn mua hàng.
- Account determination.
- Master data của đối tượng.
- Default account assignment.
- Substitution/derivation hoặc enhancement.
- Người dùng nhập trực tiếp.

Đừng coi giá trị mặc định là “đúng vì SAP tự điền”. Cần ghi quy tắc nào cung cấp giá trị và phạm vi nó được phép áp dụng.

SAP S/4HANA có cơ chế default account assignment trong các thiết lập phù hợp. Việc cấu hình default phải đi cùng account type/cost element category và phạm vi, không dùng một đối tượng chung để chữa mọi lỗi thiếu account assignment. [SAP Help — Removal of Cost Element Accounting Customizing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/f09df73ca61c4c01b71ba09f1fc0bb2e.html?q=JI44&version=2022.000)

### 6.3. Account assignment category trong mua hàng

Đối với mua trực tiếp để sử dụng/tiêu dùng, account assignment category xác định loại đối tượng được ghi nhận và dữ liệu phải cung cấp. Nó khác với cost element category trong G/L master.

SAP mô tả category mua hàng và khả năng chia account assignment cho nhiều đối tượng. Không nhầm chữ “category” ở hai vị trí là cùng một cấu hình. [SAP Help — Account Assignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/cd7eb65334e6b54ce10000000a174cb4.html?locale=en-us)

| Thuật ngữ | Nằm ở đâu/để làm gì | Ví dụ câu hỏi |
| --- | --- | --- |
| Account assignment category | Chứng từ mua hàng và quy tắc liên quan | Item mua cho cost center, order hay project? |
| Cost element category | Thuộc tính G/L/cost element | Account dùng cho loại posting CO nào? |
| G/L account | Dòng ghi sổ | Chi phí điện hay sửa chữa? |
| Receiver ID | Dòng/phần account assignment | CC-WH hay CC-ADM? |

Khi nhập nhiều account assignment ở PO, phải kiểm tra tỷ lệ/số lượng/amount và cách chúng đi qua GR/invoice. Khả năng hỗ trợ phụ thuộc quy trình. Không coi mọi app hoặc service đều có cùng tổ hợp trường.

### 6.4. Một item mua hàng chia nhiều receiver

Ví dụ một invoice dịch vụ 12 triệu được phân bổ cho ADMIN 5 triệu và kho 7 triệu. Bản chất vẫn một loại dịch vụ, tổng phải trả vẫn 12 triệu.

SAP mô tả multiple account assignment có thể tạo các phần account assignment cho một item mua hàng. Khi kiểm tra chứng từ ghi sổ, đọc các phần thực tế và tổng thay vì đòi đúng một expense line. [SAP Help — Entering Account Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/b47db65334e6b54ce10000000a174cb4.html)

Không gán nguyên 12 triệu cho ADMIN rồi thêm nguyên 12 triệu cho kho. Đó là ghi nhận gấp đôi, không phải chia receiver.

## 7. Tình huống thực hành CO02

### 7.1. Giả định

- Công ty CO02, một controlling area phù hợp đã được xác nhận.
- Kỳ 06/2026, đồng tiền VND.
- Chưa có chi phí đầu kỳ trong phạm vi ca.
- Năm invoice sau được chấp nhận là chi phí kỳ; không có thuế, tài sản, inventory hoặc tỷ giá.
- Toàn bộ invoice chưa thanh toán.
- Chưa chạy allocation hoặc settlement.
- Dữ liệu master hợp lệ trong kỳ và cho phép các posting cần thiết.
- Profit center được dẫn xuất đúng theo thiết kế nhưng không dùng để thay receiver thực.
- Không có số tiền nào ngoài bảy dòng chi phí dưới đây.

Tài khoản học tập:

| Nhãn | Bản chất |
| --- | --- |
| EXT-SVC | Dịch vụ thuê ngoài |
| ELEC | Điện năng |
| ADVERT | Quảng cáo |
| REPAIR | Sửa chữa thường xuyên |
| CONSULT | Tư vấn phục vụ hoạt động |

Tất cả được giả định là primary cost account phù hợp trong ca. Nhãn không phải số G/L chuẩn SAP.

Đối tượng học tập:

| Đối tượng | Vai trò |
| --- | --- |
| CC-ADM | Cost center hành chính, nhận thực khi được gán |
| CC-WH | Cost center kho, nhận thực khi được gán |
| IO-LAUNCH | Real internal order theo dõi chiến dịch |
| WBS-OPS | WBS nhận chi phí kỳ của công việc vận hành trong ca |
| ST-REPAIR | Statistical order theo dõi sửa chữa, không nhận thực |

Không thay ST-REPAIR thành real order trong ca chính. Nếu hệ thống không có loại đối tượng tương ứng, ghi giới hạn sandbox thay vì tự đổi giả định.

### 7.2. Năm invoice và bảy dòng chi phí

| Dòng học tập | Invoice | Bản chất/G/L | Receiver thực | Theo dõi thống kê | Số tiền |
| --- | --- | --- | --- | --- | ---: |
| L01 | INV-SVC | EXT-SVC | CC-ADM | Không thêm trong ca | 5.000.000 |
| L02 | INV-SVC | EXT-SVC | CC-WH | Không thêm trong ca | 7.000.000 |
| L03 | INV-ELEC | ELEC | CC-ADM | Không thêm trong ca | 2.000.000 |
| L04 | INV-ELEC | ELEC | CC-WH | Không thêm trong ca | 6.000.000 |
| L05 | INV-ADV | ADVERT | IO-LAUNCH | Không thêm trong ca | 6.000.000 |
| L06 | INV-REP | REPAIR | CC-WH | ST-REPAIR | 4.000.000 |
| L07 | INV-CON | CONSULT | WBS-OPS | Không thêm trong ca | 3.000.000 |

Các dòng L01–L07 là nhãn phân tích, không phải số dòng FI được áp đặt. Ghi số document/item thực tế khi chạy.

Tổng invoice:

```text
INV-SVC:  12 triệu
INV-ELEC:  8 triệu
INV-ADV:   6 triệu
INV-REP:   4 triệu
INV-CON:   3 triệu
Tổng:     33 triệu
```

### 7.3. Yêu cầu tự làm

1. Xác định bản chất và receiver thực của từng dòng.
2. Viết bút toán tổng quát của năm invoice.
3. Lập tổng chi phí theo G/L.
4. Lập tổng chi phí thực theo receiver.
5. Lập ma trận G/L × receiver thực.
6. Giải thích số 4 triệu trên ST-REPAIR và vì sao không cộng thêm vào tổng 33 triệu.
7. Xác định phải trả, tiền và chi phí kỳ trong giả định.
8. Nêu bằng chứng cần xem để kiểm tra IO-LAUNCH là real và ST-REPAIR là statistical.
9. Viết kết quả dự kiến trước khi quan sát SAP.

Không điền cột quan sát bằng cách chép đáp án. Nếu chưa chạy, ghi rõ “chưa xác minh trên SAP”.

## 8. Tự đối chiếu CO02

### 8.1. Bút toán nguồn

Giả định các invoice được ghi trực tiếp vào expense trong ca:

```text
INV-SVC:
Nợ EXT-SVC / CC-ADM     5.000.000
Nợ EXT-SVC / CC-WH      7.000.000
    Có Phải trả supplier          12.000.000

INV-ELEC:
Nợ ELEC / CC-ADM        2.000.000
Nợ ELEC / CC-WH         6.000.000
    Có Phải trả supplier           8.000.000

INV-ADV:
Nợ ADVERT / IO-LAUNCH   6.000.000
    Có Phải trả supplier           6.000.000

INV-REP:
Nợ REPAIR / CC-WH      4.000.000
    Có Phải trả supplier           4.000.000
Theo dõi thống kê cùng khoản: ST-REPAIR 4.000.000

INV-CON:
Nợ CONSULT / WBS-OPS   3.000.000
    Có Phải trả supplier           3.000.000
```

ST-REPAIR không tạo thêm một expense debit 4 triệu trong bút toán kinh tế. Nó là chiều theo dõi thống kê của L06 theo giả định.

Nếu nguồn có GR/IR hoặc quy trình mua hàng khác, trình tự bút toán có thể khác. Không cộng bút toán trực tiếp ở trên vào một luồng MM đã ghi cùng chi phí; phải lần theo nguồn thật và xác nhận tổng chỉ 33 triệu.

### 8.2. Tổng theo bản chất

Đơn vị: triệu VND.

| Bản chất | Tổng chi phí |
| --- | ---: |
| EXT-SVC | 12 |
| ELEC | 8 |
| ADVERT | 6 |
| REPAIR | 4 |
| CONSULT | 3 |
| Tổng | 33 |

Câu trả lời báo cáo này: trong kỳ, doanh nghiệp đã ghi nhận những loại nguồn lực nào và bao nhiêu. Nó chưa cho biết toàn bộ trách nhiệm nằm ở kho hay hành chính.

### 8.3. Tổng theo receiver thực

| Receiver thực | Thành phần | Tổng triệu VND |
| --- | --- | ---: |
| CC-ADM | Dịch vụ 5 + điện 2 | 7 |
| CC-WH | Dịch vụ 7 + điện 6 + sửa chữa 4 | 17 |
| IO-LAUNCH | Quảng cáo 6 | 6 |
| WBS-OPS | Tư vấn 3 | 3 |
| Tổng | | 33 |

Câu trả lời báo cáo này: khoản chi phí được giao cho những đối tượng nào. Để biết kho dùng gì, cần drill-down theo G/L.

### 8.4. Ma trận hai chiều

| Bản chất / receiver thực | CC-ADM | CC-WH | IO-LAUNCH | WBS-OPS | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| EXT-SVC | 5 | 7 | 0 | 0 | 12 |
| ELEC | 2 | 6 | 0 | 0 | 8 |
| ADVERT | 0 | 0 | 6 | 0 | 6 |
| REPAIR | 0 | 4 | 0 | 0 | 4 |
| CONSULT | 0 | 0 | 0 | 3 | 3 |
| Tổng | 7 | 17 | 6 | 3 | 33 |

Đơn vị: triệu VND. Đây là hai chiều của cùng tập dữ liệu. Không cộng tổng hàng 33 và tổng cột 33 thành 66 triệu.

Phép kiểm tra:

```text
Tổng theo bản chất = tổng theo receiver thực = 33 triệu
```

Điều kiện của phép kiểm tra: cùng phạm vi, kỳ, đồng tiền, loại actual, trước allocation/settlement và không cộng statistical view.

### 8.5. Góc nhìn thống kê

ST-REPAIR hiển thị 4 triệu của L06 để người dùng theo dõi sửa chữa. Khoản đó đã nằm trong:

```text
REPAIR 4 triệu
và trong CC-WH 17 triệu
```

Tổng kinh tế vẫn 33 triệu. Nếu lấy 33 triệu real cộng 4 triệu statistical thành 37 triệu, người đọc đã đếm lại L06.

Báo cáo statistical hữu ích để theo dõi một nhóm hoạt động cắt ngang cơ cấu receiver, nhưng phải ghi nhãn và không dùng như chi phí bổ sung.

### 8.6. Công nợ và tiền

Theo giả định tất cả chưa thanh toán:

```text
Chi phí kỳ trong ca: 33 triệu
Phải trả phát sinh: 33 triệu
Tiền chi trong ca:   0
```

Chi phí không đồng nghĩa tiền đã trả. Khi thanh toán supplier sau đó, phải kiểm tra clearing AP và biến động ngân hàng, không ghi chi phí thêm lần nữa nếu nghĩa vụ đã được ghi đúng.

## 9. Hai nhánh sửa sai độc lập

Đặt lại dữ liệu về ca CO02 đúng trước mỗi nhánh. Không cộng hai nhánh vào nhau.

### 9.1. Nhánh A: đúng bản chất, sai receiver

Giả sử L02 7 triệu dịch vụ đáng lẽ thuộc CC-ADM, nhưng đã gán CC-WH. Dữ kiện bổ sung này chỉ áp dụng nhánh A.

Trước sửa trong nhánh:

```text
EXT-SVC tổng: 12 triệu
CC-ADM tổng:  7 triệu
CC-WH tổng:  17 triệu
```

Sau chuyển đúng 7 triệu từ kho sang hành chính, giữ nguyên bản chất:

| Receiver | Trước | Điều chỉnh | Sau |
| --- | ---: | ---: | ---: |
| CC-ADM | 7 | +7 | 14 |
| CC-WH | 17 | -7 | 10 |
| IO-LAUNCH | 6 | 0 | 6 |
| WBS-OPS | 3 | 0 | 3 |
| Tổng | 33 | 0 | 33 |

Đơn vị: triệu VND.

Tổng EXT-SVC vẫn 12 triệu. Đây là sửa trách nhiệm nhận, không phải đổi dịch vụ thành điện hoặc sửa chữa.

Chọn cách sửa dựa trên nguồn và khả năng được hỗ trợ. SAP mô tả manual reposting primary cost giữ cost element ban đầu và hướng dẫn sửa lỗi tại thành phần nguồn khi thích hợp. Không tự coi mọi correction CO đều tương đương sửa toàn bộ chứng từ FI. [SAP Help — Reposting Costs and Revenues Manually](https://help.sap.com/docs/PRODUCT_ID/6fe2dad9dab7486fb4469d13552824f2/19d6d05275820226e10000000a4450e5-260.html)

Trong SAP S/4HANA, công cụ và kết quả chứng từ phụ thuộc release. Kiểm tra journal entry, các chiều liên quan và audit trail; không lặp lại máy móc kết luận kỹ thuật “chỉ CO” từ một tài liệu cũ cho mọi triển khai.

### 9.2. Nhánh B: đúng receiver, sai bản chất

Đặt lại dữ liệu. Giả sử L06 4 triệu sửa chữa ở CC-WH đã bị ghi nhầm ADVERT.

| Bản chất | Trước sửa sai | Điều chỉnh | Sau đúng |
| --- | ---: | ---: | ---: |
| ADVERT | 10 | -4 | 6 |
| REPAIR | 0 | +4 | 4 |
| Các bản chất khác | 23 | 0 | 23 |
| Tổng | 33 | 0 | 33 |

CC-WH vẫn nhận 17 triệu. Sai lệch nằm ở account, không nằm ở receiver.

Nếu chỉ repost từ CC-WH sang CC-ADM dưới account ADVERT, người dùng vừa chưa sửa bản chất vừa làm sai trách nhiệm. Cần chọn quy trình điều chỉnh/reversal đúng nguồn để sửa account và giữ đúng receiver.

Không dùng việc đổi mô tả dòng hoặc tên báo cáo để thay bút toán bản chất.

### 9.3. Bảng quyết định

| Sai ở đâu? | Điều cần thay đổi | Điều cần kiểm tra giữ đúng |
| --- | --- | --- |
| G/L/cost element | Phân loại bản chất | Receiver, amount, nguồn và đối ứng |
| Receiver | Đối tượng tiếp nhận | Bản chất, amount và nguồn |
| Real/statistical role | Master/assignment hoặc đường posting phù hợp | Không nhân đôi và không làm mất receiver thực |
| Amount/currency | Giá trị giao dịch | Căn cứ nguồn, account và receiver |
| Nguồn bị ghi trùng | Chứng từ trùng và toàn chuỗi ảnh hưởng | Nghĩa vụ đúng, một lần chi phí |
| Báo cáo lọc sai | Bộ lọc/góc nhìn | Không sửa bút toán đúng chỉ để đổi hiển thị |

Reassign Costs and Revenues là một công cụ SAP hỗ trợ điều chỉnh account assignment sai trong phạm vi khả dụng. Tài liệu có giới hạn theo loại giao dịch/ledger; phải chọn đúng công cụ cho lỗi, không coi mọi chi phí đều có thể repost bằng cùng app. [SAP Help — Reassign Costs and Revenues, New Version](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/75f600e7ea4d4545bcba137b9562ee26.html)

## 10. Truy vết và kiểm chứng trên sandbox

### 10.1. Kiểm tra master data

Với G/L:

- Đúng chart/account type/cost element category.
- Có thể dùng cho nghiệp vụ nguồn.
- Field control cho phép và yêu cầu dữ liệu phù hợp.

Với receiver:

- Đúng controlling area/company code theo thiết kế.
- Có hiệu lực trong ngày ghi nhận.
- Không bị khóa posting liên quan.
- Đúng real/statistical role.
- Đúng profit center hoặc dữ liệu dẫn xuất cần kiểm tra.
- Trạng thái order/WBS cho phép nghiệp vụ.

SAP có ứng dụng Manage Cost Centers để xem master và các validity period. Tên/version ứng dụng thay đổi theo release; dùng bản khả dụng của hệ thống đích. [SAP Help — Manage Cost Centers](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/eedd2fb11bc244108c8b76f2c6117939-3173.html)

Một ID tìm thấy trong value help chưa tự chứng minh hợp lệ với posting date. Cần kiểm tra khoảng hiệu lực và quyền sử dụng.

### 10.2. Kiểm tra nguồn và preview

Trước ghi:

1. Đọc dữ kiện nghiệp vụ để chọn bản chất.
2. Xác nhận căn cứ receiver và phân chia.
3. Ghi rõ nguồn của các giá trị mặc định.
4. Kiểm tra amount/currency và tổng phần chia.
5. Xem account assignment của từng phần.
6. Nếu có mô phỏng/preview phù hợp, so với kỳ vọng.
7. Ghi nhận warning/error đủ để giải thích, không chỉ chọn một đối tượng khác cho qua.

Không đổi G/L từ primary cost sang tài khoản khác chỉ để tránh yêu cầu CO assignment. Cách đó có thể bỏ qua kiểm soát bằng việc làm sai phân loại.

### 10.3. Kiểm tra chứng từ sau ghi

Mỗi dòng cần có:

```text
Company code / fiscal year / document / item:
Nguồn nghiệp vụ:
Account/cost element:
Amount/currency:
Posting date/period:
Real receiver:
Statistical object nếu có:
Profit center và chiều liên quan:
Đối ứng:
Chứng từ correction/reversal nếu có:
```

Một invoice chia hai dòng expense có thể có cấu trúc journal khác nhãn L01/L02 của bài. Hãy lập mapping thực tế thay vì đòi số item giống ví dụ.

Không dùng chỉ tổng header 12 triệu của INV-SVC để kết luận cả hai phần 5 và 7 triệu đúng receiver.

### 10.4. Kiểm tra báo cáo theo cùng phạm vi

Trước so tổng, ghi:

- Company code và controlling area.
- Kỳ/năm, posting date.
- Actual hay plan/commitment.
- Ledger nếu công cụ hỗ trợ.
- Transaction/company/controlling currency.
- Real/statistical và loại giá trị.
- Account/cost element group.
- Tập receiver, hierarchy và bộ lọc.
- Trước/sau allocation/settlement.
- Gross debit, credit và net.

Một báo cáo chỉ cost center sẽ không bao gồm đầy đủ real order và WBS trong ca CO02. Nếu so 24 triệu của hai cost center với 33 triệu G/L rồi kết luận thiếu 9 triệu, người dùng đã bỏ receiver IO-LAUNCH 6 triệu và WBS-OPS 3 triệu.

Tương tự, một báo cáo có cả statistical order sẽ cần tránh cộng lại 4 triệu.

### 10.5. Bảng bằng chứng

| Dòng | Kỳ vọng | Quan sát SAP | Bằng chứng |
| --- | --- | --- | --- |
| L01 | EXT-SVC/CC-ADM 5 triệu | Người học điền | Invoice/JE/item |
| L02 | EXT-SVC/CC-WH 7 triệu | Người học điền | Invoice/JE/item |
| L03 | ELEC/CC-ADM 2 triệu | Người học điền | Invoice/JE/item |
| L04 | ELEC/CC-WH 6 triệu | Người học điền | Invoice/JE/item |
| L05 | ADVERT/IO-LAUNCH real 6 triệu | Người học điền | Master/order và JE |
| L06 | REPAIR/CC-WH real 4 triệu; ST-REPAIR statistical | Người học điền | Master/line item/report |
| L07 | CONSULT/WBS-OPS real 3 triệu | Người học điền | WBS/status và JE |

Bằng chứng cần đủ xác nhận vai trò, không chỉ thấy ID có xuất hiện. Nếu không có quyền xem master, nêu giới hạn và đầu mối cần xác minh.

## 11. Phân bổ nội bộ làm thay đổi góc nhìn thế nào?

Phần này chỉ giải thích ý nghĩa, không hướng dẫn cấu hình chu kỳ phân bổ.

### 11.1. Giữ account ban đầu hay dùng account phân bổ

SAP phân biệt các phương pháp: distribution/periodic reposting giữ original cost element, còn assessment và activity allocation dùng cost element theo cơ chế tương ứng. Vì thế, receiver sau phân bổ có thể không còn hiển thị cùng account như nguồn ban đầu. [SAP Help — Overview: Allocation Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ef0dd153c9684608e10000000a174cb4.html)

Ví dụ độc lập:

- IT có 10 triệu chi phí nguồn.
- Phân bổ nội bộ 6 triệu cho kho.
- Báo cáo kho có thể nhận dưới account phân bổ theo phương pháp.
- Muốn biết 6 triệu bắt đầu từ điện, lương hay dịch vụ, phải truy sender và chứng từ nguồn.

Không kết luận “bản chất gốc không tồn tại ở đâu nữa” chỉ vì account tại receiver là account assessment. Dấu vết nguồn có thể còn ở sender và chuỗi chứng từ; cần công cụ truy phù hợp.

### 11.2. Không cộng gross debit của sender và receiver

Trong ví dụ nội bộ, 6 triệu đến kho không phải hóa đơn bên ngoài mới. Nếu sender được credit 6 và receiver debit 6 trong cùng phạm vi, net luồng nội bộ cần được đọc cùng nhau.

Một tổng “chi phí công ty” có thể bị phóng đại nếu cộng nguồn 10 và receiver 6 rồi bỏ credit sender. Cần xác định mục đích báo cáo: phân tích tổng chi phí ngoài, chi phí tại receiver, hay lịch sử luồng phân bổ.

### 11.3. Settlement không quyết định lại chính sách ghi nhận

Order/WBS có thể settlement theo thiết kế, nhưng không được suy rằng mọi chi phí trên order đều sẽ thành asset hoặc mọi khoản vào project đều phải vốn hóa.

Ca CO02 giả định WBS-OPS nhận chi phí kỳ; chưa settlement. Nếu triển khai dự án đầu tư, cần dữ kiện và bài kiểm chứng riêng.

## 12. Chẩn đoán lỗi theo bản chất và receiver

| Triệu chứng | Kiểm tra trước | Kết luận cần tránh |
| --- | --- | --- |
| Hệ thống yêu cầu CO assignment | Account type/category, field control, receiver và derivation | “Đổi sang G/L bất kỳ là được” |
| Account đúng nhưng cost center sai | Nguồn receiver/default/substitution và chứng từ | “Tổng FI đúng nên không cần sửa” |
| Receiver đúng nhưng nature sai | Tài khoản nguồn và căn cứ nghiệp vụ | “Đổi tên cost center là đủ” |
| Có cost center và order | Role real/statistical và master | “Cả hai cùng nhận thêm nguyên amount” |
| Chỉ điền profit center | Receiver thực được nhập/dẫn xuất chưa | “Profit center thay mọi cost object” |
| Cost center không thấy/không ghi được | Hiệu lực, controlling area, công ty, lock và quyền | “Master không tồn tại” |
| Báo cáo chi phí thiếu so G/L | Receiver bị bỏ, actual/statistical, currency/period | “SAP mất dữ liệu” |
| Tổng cao hơn nguồn | Gộp statistical hoặc gross sender/receiver, nguồn trùng | “Do phân bổ luôn tạo chi phí mới” |
| Sau repost tổng bản chất đổi ngoài dự kiến | Đúng account/method/nguồn correction chưa | “Mọi repost đều giữ nguyên account” |
| AP tăng sau sửa receiver | Có tạo lại invoice hoặc thay nhầm nguồn không | “Sửa CO cần thêm nghĩa vụ supplier” |

### 12.1. Default làm qua kiểm tra nhưng sai nghiệp vụ

Giả sử ELEC mặc định CC-ADM. Dòng điện kho L04 6 triệu được hệ thống tự điền CC-ADM nên posting không lỗi. Về nghiệp vụ, receiver vẫn sai.

Bằng chứng cần có:

- Giá trị đầu vào hoặc giá trị rỗng từ nguồn.
- Quy tắc/default đã áp dụng.
- Receiver cuối cùng trên posting.
- Căn cứ phân bổ điện kho.
- Kết quả sau sửa đúng.

Không chuyển mọi account về một default cost center để giảm exception. Một bảng error sạch chưa chứng minh báo cáo quản trị đúng.

### 12.2. Có tên giống nhau nhưng khác loại đối tượng

Một ID hoặc mô tả “Kho” có thể xuất hiện ở cost center, profit center hoặc order. Cần ghi loại đối tượng cùng ID.

Không trao đổi “chuyển 7 triệu sang Kho” mà không nêu account, receiver type, ID và kỳ. Đặc tả mơ hồ dễ khiến người cấu hình thay sai chiều.

### 12.3. Correction phải giữ liên kết nguồn

Khi sửa, lưu:

- Chứng từ sai và dòng cụ thể.
- Bằng chứng nghiệp vụ đúng.
- Lý do chọn correction ở nguồn hoặc CO.
- Chứng từ sửa/đảo và quan hệ.
- Số trước/sau theo account và receiver.
- Tác động AP, tax, asset hoặc chiều khác nếu có.

Không tạo invoice mới để sửa một receiver của expense đã ghi. Không chỉ thay master data rồi giả định tất cả chứng từ quá khứ tự đổi đúng.

## 13. Bài tập mở rộng độc lập

Đặt lại ca CO02 trước mỗi bài nếu dùng sandbox. Không cộng các ca dưới vào tổng 33 triệu.

### 13.1. Đề bài

**Ca A — phân loại một dòng.** Hóa đơn dịch vụ bảo vệ kho 9 triệu, chưa trả. Người ghi thuộc phòng kế toán. Hãy xác định các câu hỏi để chọn nature, receiver và đối ứng. Có được gán receiver là phòng kế toán chỉ vì họ nhập không?

**Ca B — chia invoice.** Dịch vụ 15 triệu dùng cho ADMIN 40% và kho 60%, cùng G/L. Lập số tiền từng receiver và tổng AP. Có được gán nguyên 15 triệu cho cả hai cost center không?

**Ca C — statistical order.** Invoice quảng cáo 5 triệu ghi vào cost center marketing thực và statistical order hội chợ. Báo cáo marketing 5, order 5. Tổng chi phí kinh tế là bao nhiêu?

**Ca D — real order và cost center.** Một dòng 7 triệu có real order và cost center trong tổ hợp được hỗ trợ. Cần xem gì để biết đối tượng nào nhận thực? Có thể lấy hai số 7 triệu cộng thành 14 không?

**Ca E — đúng tổng, sai account.** Sửa chữa 4 triệu ở kho bị ghi điện. Tổng receiver kho đúng. Bài kiểm tra chỉ so tổng cost center có phát hiện không? Cần chiều nào nữa?

**Ca F — report thiếu receiver.** G/L của CO02 là 33 triệu, báo cáo cost center chỉ 24 triệu. Hãy giải thích 9 triệu còn lại theo dữ kiện chính.

**Ca G — tài sản.** Mua thiết bị được xác định ghi nhận asset 20 triệu, cost center sử dụng có trong hồ sơ asset. Có được cộng 20 triệu vào expense kỳ của cost center chỉ vì thấy mã cost center không?

**Ca H — commitment.** PO dịch vụ 10 triệu đã lưu, chưa có sự kiện ghi chi phí thực theo quy trình. Report commitment 10 triệu và actual 0. Có mâu thuẫn không?

### 13.2. Gợi ý tự đối chiếu

**Ca A.** Nature cần dựa vào loại dịch vụ được doanh nghiệp chấp nhận trong chart of accounts. Receiver dựa nơi sử dụng/chịu trách nhiệm chi phí. Supplier payable là đối ứng khi invoice được ghi theo giả định, chưa có cash outflow. Người nhập không quyết định receiver chỉ từ bộ phận của mình.

**Ca B.**

```text
ADMIN: 15 ×40% =6 triệu
Kho:   15 ×60% =9 triệu
Tổng:             15 triệu
AP:               15 triệu
```

Hai phần chia cùng nature. Gán nguyên 15 cho mỗi nơi sẽ thành 30 triệu, sai giá trị nguồn.

**Ca C.** Chi phí là 5 triệu. Order thống kê theo dõi lại cùng khoản, không tạo thêm expense. Kiểm tra role trong master và báo cáo trước khi cộng.

**Ca D.** Xem order là real, logic account assignment, line item và báo cáo role. Trong tổ hợp được mô tả, order nhận thực còn cost center là statistical. Không cộng hai góc nhìn cùng amount.

**Ca E.** Không thể chỉ dựa tổng receiver. Cần G/L/cost element và nguồn chứng minh bản chất. Sửa nature đúng, giữ receiver nếu receiver đã đúng; không chuyển sang cost center khác để chữa account.

**Ca F.** Hai cost center: CC-ADM 7 và CC-WH 17 =24 triệu. Real order 6 và WBS 3 =9 triệu. Tập receiver toàn ca mới bằng 33 triệu. Không có bằng chứng thiếu dữ liệu chỉ từ việc báo cáo cost center thấp hơn tổng toàn phạm vi.

**Ca G.** Không. Dữ kiện đã xác định asset, nên phải đọc nghiệp vụ ghi nhận và chi phí phát sinh sau đó theo quy trình. Mã cost center trong master không tự biến asset acquisition thành expense. Bài này không tự quyết định vốn hóa.

**Ca H.** Không nhất thiết mâu thuẫn. Commitment và actual là các loại giá trị khác nhau. Phải xác nhận sự kiện tạo actual theo quy trình. Không cộng commitment 10 và actual tương lai của cùng nghĩa vụ như hai khoản chi phí mới.

## 14. Hồ sơ bằng chứng và tiêu chí hoàn thành

### 14.1. Mẫu hồ sơ

```text
Mã ca:
Sản phẩm / edition / release:
Company code / controlling area:
Kỳ / đồng tiền / ledger:
Thời điểm kiểm tra:

Nguồn:
Invoice/material/service/other document:
Khóa chứng từ + năm + item:
Mô tả nghiệp vụ:
Amount/currency:
Sự kiện ghi nhận chi phí:

Bản chất:
G/L/cost element:
Account type/category:
Căn cứ chọn account:
Nguồn nhập/dẫn xuất account:

Receiver:
Loại và ID nhận thực:
Company/validity/status:
Statistical object nếu có:
Profit center và nguồn dẫn xuất:
Căn cứ chọn/chia receiver:
Tỷ lệ/số tiền từng phần:

Kết quả:
Journal entry/item:
Real/statistical role quan sát:
Báo cáo theo account:
Báo cáo theo receiver:
Bộ lọc actual/plan/commitment/currency:
Trước/sau allocation hoặc settlement:

Correction nếu có:
Sai ở account hay receiver:
Nguồn và lý do:
Chứng từ sửa/đảo:
Tổng trước/sau:
Các chiều cần đối chiếu lại:

Kỳ vọng:
Quan sát:
Chênh lệch:
Phần chưa xác minh:
```

### 14.2. Tiêu chí nghiệm thu CO02

| Hạng mục | Kết quả dự kiến | Quan sát |
| --- | --- | --- |
| Tổng expense ban đầu | 33 triệu | Người học điền |
| Tổng theo nature | 12 +8 +6 +4 +3 =33 | Người học điền |
| Tổng receiver thực | 7 +17 +6 +3 =33 | Người học điền |
| ST-REPAIR | Statistical 4 triệu, không cộng thêm | Người học điền |
| AP | 33 triệu chưa trả | Người học điền |
| Cash outflow | 0 trong ca | Người học điền |
| Nguồn chia | INV-SVC 5/7; INV-ELEC 2/6 | Người học điền |
| Nhánh sửa receiver | Account tổng không đổi; receiver đổi đúng | Người học điền |
| Nhánh sửa account | Receiver giữ đúng; nature đổi đúng | Người học điền |
| Không trùng | Không thêm expense do statistical/correction | Người học điền |

Khi chưa chạy, ghi “chưa xác minh trên SAP”. Một kết luận hoàn chỉnh phải trả lời được chi phí gì, receiver thực nào, amount bao nhiêu và nguồn chứng minh nào. Với CO02, năm bản chất và bốn nhóm receiver cùng mô tả 33 triệu; số 4 triệu thống kê là góc nhìn bổ sung của khoản sửa chữa đã có, không phải chi phí mới.
