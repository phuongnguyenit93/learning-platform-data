# Đối chiếu lệnh nội bộ từ lúc ghi nhận chi phí đến phân bổ và quyết toán cho đối tượng nhận

Một internal order có số dư bằng 0 chưa đủ chứng minh quy trình đã đúng. Chi phí có thể đã được chuyển sang sai bộ phận, một phần bị bỏ khỏi báo cáo hoặc một hóa đơn bị tính hai lần ở hai bước của MM. Đối chiếu phải trả lời được: **chi phí nào vào order, credit nào làm giảm order, phần nào đã chuyển bằng phân bổ và phần nào được settlement cho receiver nào**.

Bài học đi theo chuỗi bằng chứng từ FI/MM/CO đến order, rồi đến các đối tượng nhận. Trọng tâm là kiểm tính đủ, đúng dấu, đúng đối tượng và đúng luồng; mỗi tổng cần có chứng từ hoặc quy tắc hỗ trợ.

## 1. Mục tiêu, phạm vi và quy ước

### 1.1. Kết quả cần đạt

Sau bài học, người học có thể:

- Lập hồ sơ đối chiếu một real internal order theo kỳ và toàn bộ lịch sử cần xem.
- Tách chi phí nguồn, điều chỉnh nguồn, allocation/reposting và settlement.
- Nối primary cost từ FI/MM và secondary cost từ CO đến order.
- Kiểm sender–receiver của một lần phân bổ và một lần settlement.
- Giải thích vì sao source cost, số dư order và chi phí receiver có thể khác nhau nhưng cùng đúng.
- Điều tra thiếu nguồn, sai receiver, thiếu mapping, chạy trùng, đảo hoặc phát sinh muộn.
- Đưa ra kết luận hoàn tất với giới hạn và các nghĩa vụ còn mở.

### 1.2. Phạm vi edition

Phần thực hành phù hợp SAP ERP và SAP S/4HANA on-premise/private có hỗ trợ overhead internal order và các chức năng được dùng. Tên app, transaction, loại đối tượng được hỗ trợ và tham số xử lý cần kiểm theo release thực tế.

SAP S/4HANA Cloud Public Edition triển khai mới dùng project cho nhu cầu tương ứng; không mặc định áp luồng tạo internal order của bài. SAP nêu tình trạng không hỗ trợ và ngoại lệ lịch sử cho một số khách hàng cũ tại [KBA 2853554 — Internal Order is not supported in SAP S/4HANA Cloud Public Edition](https://userapps.support.sap.com/sap/support/knowledge/en/2853554). Ngoại lệ legacy không phải thiết kế mặc định cho dự án Public Edition mới.

Bài dùng real overhead order, receiver là cost center, không có doanh thu, thuế, ngoại tệ, vốn hóa, WIP hay settlement qua pháp nhân. Nếu receiver là tài sản, profitability segment hoặc đối tượng khác, cần mở rộng tiêu chí đối chiếu theo phạm vi tương ứng.

### 1.3. Quy ước số và dấu

- Debit tăng chi phí tại một đối tượng được trình bày dương.
- Credit giảm chi phí tại đối tượng đó được trình bày âm trong bảng biến động.
- Khi cột tên “credit” ghi số dương, đó là trị tuyệt đối của credit để tiện tính; tên cột phải rõ.
- Các ví dụ có nhãn độc lập không cộng vào nhau.
- Nhãn chứng từ và account trong bài là dữ liệu học tập, không phải mã bắt buộc của SAP.
- Số dư đầu kỳ chỉ bằng 0 khi tình huống nêu rõ.

“Chi phí nguồn” trong bài là lớp phát sinh công việc trước các credit chuyển đi do reposting/settlement, đã xét điều chỉnh nguồn hợp lệ. “Nguồn” có thể bao gồm chi phí nhận từ hoạt động/assessment nội bộ; không chỉ là hóa đơn mua ngoài.

## 2. Vẽ đường đi của chi phí trước khi lấy số

### 2.1. Sơ đồ kiểm chứng

~~~text
FI: hóa đơn và điều chỉnh ------------------+
MM: nhận dịch vụ / xuất vật tư -------------+--> Real internal order
CO: activity allocation / assessment ------+       |
                                                   | chi phí đã tập hợp
                                                   v
                                      Reposting/phân bổ ra ngoài, nếu có
                                                   |
                                                   | phần còn lại đủ điều kiện
                                                   v
                                              Settlement
                                                   |
                                                   v
                                          Receiver cuối được chỉ định
~~~

Mỗi mũi tên cần có dấu vết: chứng từ nguồn, cycle/segment, allocation document hoặc settlement document. Không dùng một tổng cuối để suy rằng mọi mũi tên trước đó đều đúng.

### 2.2. Một đối tượng có thể đổi vai trò trong từng bước

| Bước | Sender hoặc nơi phát sinh | Receiver hoặc nơi tập hợp |
|---|---|---|
| Ghi hóa đơn dịch vụ | Chứng từ FI/MM làm phát sinh chi phí | Real order nhận chi phí |
| Activity allocation | Cost center cung cấp hoạt động | Order nhận chi phí hoạt động |
| Assessment vào order | Cost center/đối tượng sender được phép | Order nhận phần phân bổ |
| Periodic reposting từ order | Order đang giữ primary cost | Cost center hoặc receiver phù hợp |
| Settlement | Order giữ phần chi phí cần chuyển | Receiver trong settlement rule |

Order là receiver ở bước trước có thể là sender ở bước sau. Cột “receiver” trên một báo cáo allocation không nhất thiết là receiver cuối của settlement. Khi trao đổi lỗi, phải ghi rõ đang nói đến bước nào.

### 2.3. Tách real order khỏi statistical order

Real order tập hợp chi phí thực và có thể chuyển chi phí theo thiết kế. Statistical order ghi nhận thông tin song song với real cost object và không được settlement như một real sender. SAP trình bày tại [Using Overhead Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/using-overhead-orders).

Ví dụ độc lập: một chi phí 8 chịu thật tại CC-ADMIN và hiển thị thống kê tại IO-STAT. Chi phí thực của phát sinh là 8, không phải 16. Không chạy settlement cho IO-STAT chỉ để “xóa số 8” khỏi báo cáo thống kê.

Ngược lại, nếu actual chịu thật trên real order và cost center chỉ có góc thống kê, phải tìm real receiver sau settlement, không mặc định cost center hiển thị ban đầu đã chịu chi phí thực.

## 3. Hồ sơ cần có trước khi đối chiếu

### 3.1. Phạm vi tổ chức, thời gian và giá trị

| Dữ liệu | Điều cần xác nhận |
|---|---|
| Product, edition, release | Chức năng được hỗ trợ và báo cáo đang đọc nguồn nào |
| Order/order type | Đúng công việc và đúng loại collector |
| Real/statistical indicator | Đúng đối tượng chịu chi phí thực |
| Controlling area/company code | Cùng phạm vi đối chiếu |
| Fiscal year/period | Một kỳ, lũy kế năm hay toàn vòng đời |
| Posting period và settlement period | Có cùng hay khác kỳ; ảnh hưởng điều tra phát sinh muộn |
| Ngày chốt trích xuất | Không so dữ liệu trước và sau posting mới mà thiếu cầu nối |
| Currency type, currency, đơn vị | Đồng nhất trước khi cộng hoặc so |
| Ledger/valuation nếu áp dụng | Không suy số dư của một ledger cho mọi ledger |
| Loại giá trị/business transaction | Actual, commitment, plan và statistical không bị trộn |
| Account/cost element scope | Bao gồm primary, secondary, credit và reversal liên quan |
| Status/lock và quyền | Giao dịch nào được phép, dữ liệu nào người chạy được xem |

Trong mô hình parallel accounting, settlement và kết quả theo ledger cần được xét đúng cơ sở. SAP mô tả các yêu cầu và ứng dụng liên quan trong [Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA).

Không cần mở mọi chi tiết kỹ thuật trong báo cáo quản trị. Tuy nhiên hồ sơ đối chiếu phải giữ được chúng để người khác tái lập kết quả.

### 3.2. Dữ liệu chủ và quy tắc tại thời điểm phát sinh

Tối thiểu cần biết:

- Order type, tổ chức và người chịu trách nhiệm.
- System status và user status có hiệu lực.
- Các receiver và quy tắc phân bổ đã được phê duyệt.
- Settlement profile, allocation structure và source structure nếu dùng.
- Hiệu lực của distribution rules và settlement type.
- Cycle/segment và tiêu thức của những allocation trước settlement.
- Thay đổi master/rule nào xảy ra sau lần chạy đang kiểm.

Responsible cost center là thông tin trách nhiệm quản lý; nó không tự thay thế receiver trong settlement rule. Tên người phụ trách cũng không tự cấp quyền chạy allocation hoặc sửa rule.

Khi chứng từ lịch sử sai receiver, kiểm quy tắc đã được sử dụng tại thời điểm chạy. Master đang hiển thị hôm nay có thể đã khác với quy tắc của kỳ trước.

### 3.3. Tổ chức bộ bằng chứng

| Nhóm | Tài liệu/dữ liệu cần lưu |
|---|---|
| Nguồn | FI/MM/material/activity documents và điều chỉnh |
| Tập hợp order | Line items, tổng theo account và loại giao dịch |
| Allocation | Cycle/segment, base/tracing factor, test/update log, chứng từ |
| Settlement | Rule có hiệu lực, test/update log, settlement/reversal documents |
| Receiver | Dòng nhận từ từng bước, account, partner/reference nếu có |
| Hoàn tất | PO/commitment, hóa đơn muộn, residual và phê duyệt kết thúc |

Một số bước có quan hệ nhiều nguồn–nhiều receiver. Không ép mọi dòng receiver phải có quan hệ một-một với một invoice. Khi hệ thống tổng hợp bằng assessment hoặc settlement account, cần dùng chứng từ và cấu trúc mapping để nối nhóm nguồn với nhóm nhận.

## 4. Kiểm chi phí nguồn vào order

### 4.1. Hóa đơn trực tiếp FI

Một invoice mua dịch vụ không qua PO có thể ghi chi phí và gán internal order. SAP minh họa tại [Posting Incoming Invoices to Internal Orders](https://learning.sap.com/courses/internal-order-accounting/posting-incoming-invoices-to-internal-orders_f2f4348c-e004-4a62-b0a2-1aaf1a1df269).

Với số giả định 20 triệu, bỏ qua thuế:

~~~text
Nợ chi phí dịch vụ 20, gán real order
Có công nợ nhà cung cấp 20
~~~

Đối chiếu dòng chi phí 20 với order, không lấy tổng toàn invoice có thể gồm thuế hoặc nhiều đối tượng khác. Kiểm company code, năm, số chứng từ, item, account, order và posting period.

Thanh toán sau đó làm giảm công nợ và ngân hàng; không phải bước settlement của order. Công nợ chưa trả không chứng minh chi phí còn chưa ghi vào order.

### 4.2. Nguồn MM và nguy cơ đếm hai lần

Với dịch vụ hoặc vật tư mua có account assignment, phải theo luồng PR/PO, nhận hàng/dịch vụ, invoice và accounting documents. Thời điểm actual hình thành phụ thuộc quy trình.

Cần trả lời:

1. Chi phí đã được ghi nhận tại bước nào?
2. Invoice sau đó chỉ xử lý đối ứng hoặc có thêm price variance/điều chỉnh?
3. Giá trị nào thực sự làm tăng cost trên order?
4. Bản trích xuất đang cộng logistics value hay accounting cost?

Nếu cùng dịch vụ 20 có ở receiving document và invoice, không mặc định chi phí tăng thành 40. Phải đọc accounting impact của từng bước.

SAP mô tả các nguồn FI/MM/CO và logic real/statistical tại [Creating Event-Based Postings Within and Outside Management Accounting](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/creating-event-based-postings-within-and-outside-management-accounting).

### 4.3. Xuất vật tư từ tồn kho

Mua vật tư vào kho và xuất dùng cho order là hai thời điểm khác nhau. Khi xuất dùng, chứng từ MM gán order có thể dẫn đến debit chi phí tiêu dùng và credit tồn kho. SAP mô tả tại [Posting Materials Issue with Assignment to an Internal Order](https://learning.sap.com/courses/internal-order-accounting/posting-materials-issue-with-assignment-to-an-internal-order_f6536a2f-7a7a-4299-a056-87d58bb3153a).

Đối chiếu tối thiểu:

| Thành phần | Câu hỏi |
|---|---|
| Material document/item | Đúng chứng từ xuất của công việc? |
| Material, lượng, đơn vị | Đúng mức tiêu dùng, có reversal/return không? |
| Order | Đối tượng nhận chi phí có đúng? |
| Giá trị kế toán | Có khớp cơ sở valuation của chứng từ? |
| Kỳ | Chi phí nằm trong kỳ đang kiểm? |

Đơn giá kế hoạch mua không luôn là đơn giá valuation của lần xuất. Nếu số tiền khác kỳ vọng, kiểm valuation và quantity trước khi cho rằng order bị thiếu chi phí.

### 4.4. Activity allocation

Đối với chi phí hoạt động, order nhận debit, sender cung cấp hoạt động nhận credit. Bằng chứng phải có quantity, activity type và cơ sở giá.

Ví dụ độc lập:

~~~text
100 giờ hỗ trợ × 0,20 triệu/giờ = 20 triệu
  Sender CC-IT: credit 20
  Receiver real order: debit 20
~~~

Khoản 20 là chi phí nhận nội bộ của công việc. Nó không phải một invoice ngoài mới. Nếu có actual price revaluation sau đó, cần đưa delta hợp lệ vào phạm vi trước khi chốt settlement.

SAP mô tả periodic debit postings và revaluation của order tại [Periodic Debit Postings](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/periodic-debit-postings).

### 4.5. Assessment hoặc các nguồn phân bổ vào order

Một order có thể nhận phần chi phí từ cost center qua phương pháp được hỗ trợ. Với assessment, thông tin nguồn có thể được gom vào assessment cost element; account trên order không nhất thiết giống account mua ngoài ban đầu của sender.

Cần kiểm:

- Sender đúng phạm vi và kỳ.
- Base/tracing factor hoặc fixed share đúng phê duyệt.
- Receiver order đúng.
- Assessment account đúng cấu hình.
- Test run và update run có cùng dữ kiện không.
- Chứng từ có bị đảo/chạy lại trước khi lấy số không.

Không gọi mọi debit nội bộ là “assessment”. Phải đọc loại nghiệp vụ; activity allocation, overhead calculation và assessment có cơ sở, account và dấu vết khác nhau.

## 5. Phân biệt các phương pháp chuyển chi phí

### 5.1. Bảng đọc luồng

| Phương pháp | Chi phí/giá trị xử lý trong phạm vi điển hình | Account/cost element tại receiver | Điểm kiểm chứng |
|---|---|---|---|
| Periodic reposting | Primary cost | Giữ original cost element | Khóa phân bổ và sender/receiver line items |
| Distribution | Primary cost từ sender phù hợp | Giữ original cost element | Nguồn và tiêu thức phân bổ |
| Assessment | Primary và secondary cost từ sender phù hợp | Assessment secondary cost element | Nhóm nguồn, allocation base, assessment account |
| Activity allocation | Hoạt động được định lượng/định giá | Activity allocation account | Quantity, activity type, rate |
| Order settlement | Phần chi phí đủ điều kiện còn trên sender | Original hoặc settlement cost element theo cấu hình | Rule, mapping và settlement documents |

SAP so sánh các phương pháp tại [Overview: Allocation Methods](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ef0dd153c9684608e10000000a174cb4.html). Bảng này giúp đọc luồng, không cấp quyền dùng mọi phương pháp với mọi loại sender.

### 5.2. Giới hạn sender và công cụ

Trong phạm vi classic overhead allocation được SAP mô tả, internal order có thể là receiver của distribution/assessment; periodic reposting hỗ trợ order làm sender hoặc receiver phù hợp. Không lấy order làm sender của một classic distribution/assessment chỉ vì nó đang có chi phí.

Tài liệu [Explaining Periodic Credit Postings](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/explaining-periodic-credit-postings) cũng nêu giới hạn Manage Allocations đối với internal orders trong phạm vi khóa học. Khi triển khai, xác nhận context và release hỗ trợ thay vì chọn app chỉ theo tên “allocation”.

Ca chính dùng assessment **vào** order, periodic reposting **từ** order và settlement phần còn lại. Các hướng đã được tách rõ để không trộn vai trò sender.

### 5.3. Periodic reposting khác settlement

Periodic reposting có thể chuyển primary costs và giữ original cost element. Nó tạo line items để theo dõi sender và receiver. Xem [Periodic Reposting](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880506.html).

Settlement dùng settlement rule/profile và có thể xử lý phần primary lẫn secondary đủ điều kiện theo mapping. Không dùng periodic reposting để thay settlement cho mọi secondary cost.

Ví dụ độc lập: order có dịch vụ primary 30 và activity secondary 10. Nếu một periodic reposting hợp lệ chuyển 6 từ nhóm dịch vụ, phần còn lại là primary 24 và secondary 10. Settlement trong thiết kế tiếp theo cần xử lý 34, không phải 40 và không chỉ 24.

### 5.4. Đọc cost element trong S/4HANA

Trong S/4HANA, primary và secondary costs gắn với G/L accounts. Không áp hướng dẫn tạo cost element riêng của ERP vào mọi hệ thống S/4HANA. SAP mô tả mô hình integrated actual trong [Discussing the Universal Journal](https://learning.sap.com/courses/outlining-cost-management-and-profitability-analysis/discussing-the-concept-of-the-universal-journal_f62cf151-5562-44f5-8ff6-df16fb232e94).

Các category như 21 cho internal settlement, 42 cho assessment và 43 cho activity allocation giúp đọc bản chất luồng; account number cụ thể do hệ thống cung cấp. Xem [Cost Element Categories](https://help.sap.com/docs/SAP_ERP_SPV/b42281c1645049a4b07c0ab25ec8b899/8f0ad553088f4308e10000000a174cb4.html).

Không suy rằng “nội bộ CO” luôn đồng nghĩa không có dữ liệu journal trong S/4HANA. Đối chiếu theo document model, ledger và report của hệ thống đang dùng.

## 6. Kiểm cấu hình quyết toán bằng câu hỏi nghiệp vụ

### 6.1. Profile, rule và structures có vai trò khác nhau

| Thành phần | Câu hỏi kiểm chứng | Sai lệch thường gặp |
|---|---|---|
| Settlement profile | Loại receiver/phương pháp chia nào được phép; settlement có yêu cầu gì? | Receiver không được phép hoặc yêu cầu khác kỳ vọng |
| Distribution rule | Ai nhận, bao nhiêu, hiệu lực khi nào, settlement type gì? | Sai receiver/tỷ lệ/kỳ |
| Allocation structure | Nhóm cost element nguồn được chuyển bằng account nào? | Thiếu nhóm primary/secondary hoặc account không đúng |
| Source structure, nếu dùng | Nhóm nguồn nào áp quy tắc receiver riêng? | Chi phí thuộc source assignment khác dự kiến |

SAP mô tả các lớp này tại [Settlement Parameters](https://help.sap.com/docs/SAP_ERP_SPV/344eeec6ef34438dbce0a2cb90701130/3d87d0531d8b4208e10000000a174cb4.html?version=6.06.33).

Khi toàn bộ nhóm nguồn chia cùng một tỷ lệ, không cần tự đưa thêm một quy tắc source routing. Nếu thiết kế yêu cầu vật tư về receiver A và hoạt động về receiver B, hồ sơ phải chỉ ra source assignments và các dòng rule tương ứng.

### 6.2. PER, FUL và phần đã settlement

PER xử lý theo kỳ; FUL xét các chi phí tích lũy chưa được settlement đến kỳ xử lý theo quy định. Rule còn có hiệu lực thời gian và giới hạn sửa sau khi sử dụng. Xem [Distribution Rule](https://help.sap.com/docs/SAP_ERP/344eeec6ef34438dbce0a2cb90701130/3a87d0531d8b4208e10000000a174cb4.html).

FUL không có nghĩa mỗi lần chạy lại ghi thêm toàn bộ lịch sử. Với PER, số dư toàn vòng đời bằng 0 cũng không tự chứng minh mọi kỳ đã xử lý đúng; cần xem lịch sử debit/credit và các kỳ có số dư bù trừ.

Bài dùng tỷ lệ 100% vì đó là thiết kế của tình huống. Không áp yêu cầu tổng 100% hay số dư 0 như luật cho mọi profile. Khi có settlement một phần hợp lệ, phần còn lại phải được giải thích theo rule/profile và quy định quản trị.

### 6.3. Thiếu mapping cần đọc log, không tự suy “chạy được phần còn lại”

Nếu nguồn có thêm assessment account nhưng allocation structure chưa bao phủ, test run có thể báo lỗi. Cần xác định lần chạy có cập nhật gì và có document nào thực sự được tạo.

Không mặc định hệ thống sẽ bỏ qua riêng account thiếu mapping rồi settle các account còn lại. Một order còn số dư có thể do profile cho partial, sai kỳ, có posting mới hoặc lỗi xử lý chưa cập nhật; các trường hợp này khác nhau.

Mọi phép tính “đáng lẽ chuyển được bao nhiêu” phải được kiểm bằng log và chứng từ thực tế, không chỉ dựa trên số dư.

## 7. Ca xuyên suốt: từ chi phí tập hợp đến ba nơi chịu chi phí

### 7.1. Bối cảnh và dữ kiện

Doanh nghiệp dùng real overhead order IO-DEMO-26 để tập hợp một lô chi phí cho hoạt động cải tạo khu trình diễn. Một phần phí chung được phân bổ sang CC-SHARED; phần chi phí còn thuộc order được settlement về hai đơn vị hưởng lợi.

- Company code VN10, controlling area A100.
- Kỳ đối chiếu: 6/2026; tất cả posting trong ca cùng kỳ.
- Đơn vị: **triệu VND**, cùng currency type và cơ sở đánh giá.
- Số dư đầu kỳ order và phần giá trị thuộc ca tại các receiver là 0.
- Profile/status cho phép các nghiệp vụ; order là real, không statistical.
- Không có doanh thu, thuế, tỷ giá, vốn hóa, WIP hoặc posting ngoài danh sách.
- Không có settlement cũ hoặc kỳ sau đã xử lý trước ca.
- Tất cả nguồn đã được ghi nhận một lần; không cộng receiving và invoice như hai chi phí riêng.
- Periodic reposting chuyển cố định 15 từ nhóm dịch vụ primary của order sang CC-SHARED theo thiết kế/phê duyệt.
- Sau reposting, settlement PER chuyển toàn bộ phần đủ điều kiện: CC-OPS 60%, CC-ENG 40%.
- Có hai nhóm mapping settlement: primary còn lại và secondary, dùng hai settlement accounts minh họa.
- Một PO dịch vụ còn commitment 12 tại ngày chốt; không coi phần này là actual hoặc số tiền cần settlement.

Tất cả mã account và nhãn chứng từ sau chỉ dùng để học; không sao chép làm cấu hình chuẩn.

### 7.2. Lớp 1 — nguồn chi phí trên order

| Nhãn | Nghiệp vụ | Account minh họa | Debit order | Credit điều chỉnh nguồn |
|---|---|---|---:|---:|
| FI-01 | Invoice dịch vụ trực tiếp | 610100 | 80 | 0 |
| MM-01 | Phần dịch vụ PO đã thực hiện và ghi nhận | 610100 | 20 | 0 |
| CM-01 | Credit memo giảm invoice FI-01 | 610100 | 0 | 10 |
| GI-01 | Xuất vật tư dùng cho công việc | 620100 | 30 | 0 |
| AC-01 | 100 giờ hỗ trợ × 0,20 | 943000 | 20 | 0 |
| AS-01 | Assessment vào order theo cycle hợp lệ | 942000 | 10 | 0 |
| **Tổng nguồn** | | | **160** | **10** |

~~~text
Dịch vụ primary ròng = 80 + 20 - 10 = 90
Vật tư primary       = 30
Hoạt động secondary  = 20
Assessment secondary = 10

Nguồn primary ròng   = 90 + 30 = 120
Nguồn secondary      = 20 + 10 = 30
Tổng nguồn ròng      = 160 - 10 = 150
~~~

Tại thời điểm này, order có số dư 150. “Tổng debit 160” khác “nguồn ròng 150” vì đã có credit memo 10. Không xóa CM-01 khỏi bộ lọc chỉ vì muốn xem chi phí gốc; phải xác định rõ đang xem debit gộp hay chi phí ròng.

### 7.3. Nối từng nguồn với đối ứng cần kiểm

| Nhãn | Điểm nối cần có | Kết quả kỳ vọng trong ca |
|---|---|---|
| FI-01 | Invoice/accounting document và dòng expense gán order | +80 trên order |
| MM-01 | PO/item, receiving/service record và accounting impact | +20 được đếm một lần |
| CM-01 | Chứng từ giảm giá tham chiếu FI-01, cùng phạm vi order | −10 tại nhóm dịch vụ |
| GI-01 | Material document/item, lượng và valuation | +30 chi phí, đối ứng tồn kho phù hợp |
| AC-01 | Cost center cung cấp, activity type, 100 giờ, rate | +20 order, −20 sender |
| AS-01 | Cycle/segment, nguồn, base và order receiver | +10 order, −10 sender liên quan |

Trong AC-01 và AS-01, sender cost center nằm ngoài bảng receiver cuối ở bước settlement. Cần kiểm chúng để chứng minh nguồn nội bộ đúng, nhưng không cộng credit của sender như một chi phí dương mới.

Giả định PO của MM-01 có giá trị thuộc order 32, đã thực hiện phần 20 và còn commitment 12. CM-01 giảm invoice FI-01 trực tiếp, không hủy nghĩa vụ còn lại của PO này.

### 7.4. Lớp 2 — periodic reposting chuyển một phần primary cost

Theo thiết kế, 15 từ nhóm dịch vụ phải chịu ở CC-SHARED. Chương trình reposting được chạy sau khi nguồn đã được đối chiếu và trước settlement.

| Nhãn | Đối tượng | Account | Debit | Credit |
|---|---|---|---:|---:|
| RP-01 | IO-DEMO-26 | 610100 | 0 | 15 |
| RP-01 | CC-SHARED | 610100 | 15 | 0 |

~~~text
Order trước RP-01      = 150
Credit reposting      = 15
Order sau RP-01        = 135
CC-SHARED nhận         = 15
Tổng order + receiver  = 135 + 15 = 150
~~~

Account dịch vụ 610100 được giữ theo thiết kế periodic reposting. Khoản 15 là chuyển trách nhiệm trong lô chi phí đã tập hợp, không phải giảm giá từ nhà cung cấp.

Sau bước này, phần nguồn còn tại order:

| Nhóm | Sau điều chỉnh nguồn | Credit reposting | Còn trước settlement |
|---|---:|---:|---:|
| Dịch vụ primary | 90 | 15 | 75 |
| Vật tư primary | 30 | 0 | 30 |
| Hoạt động secondary | 20 | 0 | 20 |
| Assessment secondary | 10 | 0 | 10 |
| **Tổng** | **150** | **15** | **135** |

Trong hồ sơ, 150 là lô chi phí ròng đã đi vào collector; 135 là phần còn thuộc order sau luồng chuyển 15 theo thiết kế. Nếu một dashboard cần “chi phí công việc sau chuyển phần chung”, nó có thể dùng 135; phải đặt tên và phạm vi rõ, không đổi ý nghĩa của 150 một cách ngầm định.

RP-01 theo tiêu thức của cycle có thể tổng hợp một nhóm nguồn. Việc giữ original account không tự bảo đảm mỗi dòng receiver nối một-một đến một invoice cụ thể. Hồ sơ phê duyệt khoản 15 và kết quả cycle là bằng chứng bổ sung cho dòng nguồn.

### 7.5. Lớp 3 — rule và mapping cho settlement

Distribution rules:

| Receiver | Tỷ lệ | Type | Hiệu lực |
|---|---:|---|---|
| CC-OPS | 60% | PER | Kỳ 6/2026 trong ca |
| CC-ENG | 40% | PER | Kỳ 6/2026 trong ca |
| **Tổng** | **100%** | | |

Allocation structure minh họa:

| Assignment | Nguồn được bao phủ | Giá trị trước settlement | Settlement account minh họa |
|---|---|---:|---|
| PRI | 610100 và 620100 còn lại | 75 + 30 = 105 | 921100 |
| SEC | 943000 và 942000 | 20 + 10 = 30 | 921200 |
| **Tổng** | Tất cả nguồn đủ điều kiện của ca | **135** | |

Hai account settlement minh họa được thiết lập phù hợp cho internal settlement. Không suy loại account chỉ từ các chữ số 921100/921200; phải đọc master/category thực tế.

Mọi nhóm nguồn cùng dùng tỷ lệ 60/40 nên ca không dùng một source routing riêng. Trong hệ thống thật, mapping và rule phải được đọc từ master/configuration có hiệu lực, không tự lập bảng để thay thế cấu hình chưa có.

### 7.6. Lớp 4 — kết quả test rồi update settlement

Kết quả kỳ vọng của test:

~~~text
CC-OPS nhận = 135 × 60% = 81
CC-ENG nhận = 135 × 40% = 54
Order credit settlement = 81 + 54 = 135
Order sau settlement = 135 - 135 = 0
~~~

Chi tiết theo nhóm mapping:

| Settlement account | Nguồn được chuyển | CC-OPS 60% | CC-ENG 40% | Credit order |
|---|---:|---:|---:|---:|
| 921100 — nhóm primary | 105 | 63 | 42 | 105 |
| 921200 — nhóm secondary | 30 | 18 | 12 | 30 |
| **Tổng** | **135** | **81** | **54** | **135** |

Sau khi xác nhận test, update run thực hiện trên đúng dữ kiện và tạo chứng từ. Cần kiểm số tiền ghi thật, receiver thật và log thật. Test run thành công không phải bằng chứng chi phí đã chuyển.

SAP mô tả settlement là luồng chuyển chi phí và tự tạo offset credit sender tại [Settling Internal Orders](https://learning.sap.com/courses/internal-order-accounting/settling-internal-orders_e58da147-6199-44b9-866e-7cf90a994dce).

### 7.7. Bảng biến động toàn chuỗi

Bảng dưới chỉ tính giá trị thuộc ca tại từng đối tượng; không phải toàn bộ số dư của các cost center.

| Bước | IO-DEMO-26 | CC-SHARED | CC-OPS | CC-ENG | Tổng trong miền bốn đối tượng |
|---|---:|---:|---:|---:|---:|
| Sau nguồn và CM-01 | 150 | 0 | 0 | 0 | 150 |
| Sau RP-01 | 135 | 15 | 0 | 0 | 150 |
| Sau settlement | 0 | 15 | 81 | 54 | 150 |

Đây là phép kiểm bảo toàn giá trị trong miền đã xác định. Nó không khẳng định tất cả chi phí doanh nghiệp là 150, vì miền chưa gồm mọi công việc và sender cung cấp nguồn lực nội bộ.

Không cộng dòng “sau nguồn” 150 với dòng “sau settlement” 150 thành 300. Chúng là hai trạng thái của cùng lô chi phí ở hai thời điểm.

### 7.8. Tổng debit và credit tại order

~~~text
Debit nguồn gộp                    160
Credit điều chỉnh nguồn CM-01       10
Credit periodic reposting RP-01     15
Credit settlement                 135

Balance order = 160 - 10 - 15 - 135 = 0
~~~

Ba loại credit có ý nghĩa khác nhau:

| Loại credit | Số tiền | Ý nghĩa |
|---|---:|---|
| Điều chỉnh nguồn | 10 | Chi phí dịch vụ nguồn được giảm |
| Reposting ra CC-SHARED | 15 | Chuyển phần phí chung sang nơi chịu theo thiết kế |
| Settlement | 135 | Chuyển phần còn lại theo rule 60/40 |
| **Tổng credit order** | **160** | Đối ứng tổng debit 160, không phải một nghiệp vụ duy nhất |

Nếu chỉ báo “đã settlement 160 vì order credit 160”, kết luận sai: settlement thực tế là 135. Nếu báo “nguồn chi phí 0 vì debit bằng credit”, cũng sai: order đã nhận lô nguồn ròng 150 rồi chuyển đi.

### 7.9. Vì sao account nguồn chưa về 0?

Trong ca dùng settlement accounts riêng, trạng thái account tại order sau toàn chuỗi là:

| Account | Số ròng sau nguồn và reposting | Settlement debit/(credit) trên account đó | Ròng cuối account |
|---|---:|---:|---:|
| 610100 | +75 | 0 | +75 |
| 620100 | +30 | 0 | +30 |
| 943000 | +20 | 0 | +20 |
| 942000 | +10 | 0 | +10 |
| 921100 | 0 | −105 | −105 |
| 921200 | 0 | −30 | −30 |
| **Order tổng** | **+135** | **−135** | **0** |

Không yêu cầu riêng 610100, 620100, 943000 và 942000 về 0 trong thiết kế này. Các credit settlement nằm trên accounts khác. Khi đối chiếu receiver, phải nối nhóm account nguồn với settlement account theo allocation structure.

Nếu thiết kế settle bằng original cost element, cách trình bày account khác. Không lấy ví dụ dùng account riêng để áp vào report đang giữ account gốc, hoặc ngược lại.

### 7.10. Nối với báo cáo FI/CO và phạm vi primary/secondary

Một report chỉ chọn primary source accounts gán order có thể cho 120 trước reposting, trong khi nguồn ròng đầy đủ của collector là 150.

~~~text
Primary source ròng 120
+ Activity allocation 20
+ Assessment 10
= Nguồn đầy đủ 150
~~~

Sau reposting, primary source còn trên order là 105; secondary còn 30; tổng trước settlement là 135.

Không viết rằng “FI luôn bằng 120, CO luôn bằng 150”. Trong S/4HANA, secondary accounts và luồng nội bộ tích hợp trong journal; kết quả phụ thuộc bộ lọc và report. Cầu nối trên chỉ giải thích một **phạm vi chỉ primary source**, không phải sự khác nhau cố định giữa hai phân hệ.

## 8. Kiểm ngược từ receiver về nguồn

### 8.1. Receiver phải có đúng phần nhận của ca

Tại CC-OPS, không lấy toàn bộ chi phí cost center để so với 81. Cost center có thể đã có payroll, invoice trực tiếp hoặc allocation từ công việc khác.

Bộ lọc receiver cần xác định phần từ IO-DEMO-26 qua settlement. Kỳ vọng:

~~~text
CC-OPS:
  921100 từ settlement của order: 63
  921200 từ settlement của order: 18
  Tổng thuộc ca: 81

CC-ENG:
  921100: 42
  921200: 12
  Tổng thuộc ca: 54
~~~

CC-SHARED nhận 15 qua RP-01 ở 610100. Nó không nằm trong rule settlement 60/40. Nếu chỉ kiểm hai settlement receivers, tổng 135 là đúng; nếu kiểm toàn bộ nơi chịu lô chi phí, cần thêm 15.

### 8.2. Tỷ lệ đúng chưa đủ, tổng cân chưa đủ

| Kiểm tra | Kết quả đạt trong ca |
|---|---|
| Đúng tổng settlement | 81 + 54 = 135 |
| Đúng tỷ lệ | 81/135 = 60%; 54/135 = 40% |
| Đúng receiver | CC-OPS và CC-ENG theo phê duyệt |
| Đúng account mapping | Primary 105 → 921100; secondary 30 → 921200 |
| Đúng kỳ/phạm vi giá trị | Kỳ 6/2026, cùng currency/ledger như hồ sơ |
| Đúng phần đã repost | CC-SHARED 15 không bị settle lại như phần còn tại order |
| Đúng ghi nhận thật | Có update documents, không chỉ ảnh test |

Một order vẫn có thể về 0 nếu 135 được chuyển 100% vào CC-WRONG. Kiểm số dư mới chứng minh collector đã được credit, chưa chứng minh trách nhiệm chi phí đúng.

### 8.3. Bằng chứng settlement

Khi release hỗ trợ, Display Settlement Documents giúp xem lịch sử, sender/receiver, số tiền, journal entries, rule và người/thời điểm xử lý. SAP mô tả tại [Display Settlement Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/4ecc16bf6e5d4c7092cf5dbad73c7cbe.html).

Hồ sơ phải giữ quan hệ:

~~~text
Rule có hiệu lực
      ↓
Lần test và kết quả mong đợi
      ↓
Lần update và settlement document
      ↓
Order credit + receiver debit
      ↓
Dòng journal/CO tương ứng theo mô hình hệ thống
~~~

Một số report tổng hợp không hiện mọi partner/reference. Khi đó drill xuống document/line items; không suy rằng không có nguồn chỉ vì layout đang không chứa cột đó.

## 9. Số dư 0 vẫn còn những câu hỏi chưa được trả lời

### 9.1. Commitment còn mở

Trong ca, PO của MM-01 vẫn còn commitment 12:

~~~text
Actual đã ghi nhận và chuyển đi = 150 trong lô nguồn
Order balance sau settlement   = 0
Commitment PO còn mở           = 12
~~~

12 không phải actual để settlement cùng 135; nó đại diện nghĩa vụ chưa thực hiện theo dữ kiện. Khi phần đó phát sinh actual ở kỳ sau, cần ghi nhận và xử lý theo quy trình tương ứng.

Không kết luận đã hoàn tất nghĩa vụ mua chỉ từ số dư order 0. Cần chủ nhiệm và mua hàng xác nhận phần còn 12 sẽ thực hiện hay hủy hợp lệ.

### 9.2. Status và thanh toán

Created, Released, TECO và Closed kiểm soát các nghiệp vụ khác nhau; system status và user status cùng tác động. TECO có thể dùng khi công việc đã kết thúc nhưng còn hóa đơn chờ ghi nhận. Xem [Status Management](https://learning.sap.com/courses/internal-order-accounting/status-management_c5f78420-0e48-4e6d-b41c-95a24369fb38).

Settlement không tự trả công nợ, không tự chuyển trạng thái Closed và không tự xóa commitment. Trước khi đóng hồ sơ cần kiểm cả nghiệp vụ chưa xử lý và điều kiện profile/status.

### 9.3. Budget và chi phí đã chuyển

Nếu order có AVC, không dùng số dư sau settlement để tự suy budget đã trở lại toàn bộ. Logic assigned value có thành phần và ngoại lệ riêng. Phạm vi bài là đối chiếu luồng actual; nếu có quyết định budget, lấy assigned-value logic của hệ thống và kiểm riêng.

## 10. Phát sinh muộn, chạy lại và sửa sai

Các nhánh dưới đây độc lập, đều bắt đầu từ ca gốc đã settlement đúng. Không cộng các nhánh vào nhau.

### 10.1. Nhánh A — credit memo đến sau settlement

Sau lần settlement 135, có thêm credit memo 6 giảm dịch vụ FI-01 trong cùng kỳ 6. Giả định:

- Rule 60/40 không đổi.
- RP-01 là khoản cố định 15 đã đúng và không đổi.
- Không có settlement kỳ sau hoặc điều chỉnh khác.
- Kỳ, status và quyền cho phép xử lý bổ sung.
- Các chứng từ settlement còn đáp ứng điều kiện chạy lại.

Sau khi credit memo mới ghi:

~~~text
Nguồn ròng mới            = 150 - 6 = 144
Đã repost sang CC-SHARED  = 15
Phần phải settlement ròng = 144 - 15 = 129
Đã settlement trước       = 135
Chênh cần điều chỉnh      = 129 - 135 = -6
~~~

Kỳ vọng test settlement bổ sung:

~~~text
CC-OPS giảm phần nhận = 6 × 60% = 3,60
CC-ENG giảm phần nhận = 6 × 40% = 2,40

CC-OPS nhận ròng cuối = 81 - 3,60 = 77,40
CC-ENG nhận ròng cuối = 54 - 2,40 = 51,60
CC-SHARED không đổi   = 15
Tổng nơi chịu cuối   = 77,40 + 51,60 + 15 = 144
~~~

Trên order, credit nguồn mới làm balance tạm thời âm 6; phần điều chỉnh settlement cần tạo tác động đối ứng phù hợp để order về 0. Không mô tả mọi lần settlement đều chỉ credit order: khi giá trị cần xử lý âm, dấu điều chỉnh có thể ngược lại.

SAP mô tả xử lý settlement lặp theo phát sinh mới và điều kiện của lịch sử/kỳ tại [Settlement Methods](https://help.sap.com/docs/SAP_ERP_SPV/8cf202ad62c04521b934c06b4a898efd/4687d0531d8b4208e10000000a174cb4.html). Kết quả trên phải được xác nhận bằng test và document thật trong cấu hình đang dùng.

Không tự nhập một bút toán credit 6 lên receiver rồi chạy thêm settlement mà không biết hệ thống sẽ xử lý phần nguồn mới ra sao. Làm vậy có thể điều chỉnh cùng một vấn đề hai lần.

### 10.2. Nhánh B — settlement đúng tổng nhưng sai receiver

Giả sử lần chạy gốc đã chuyển 81 cho CC-OPS và 54 cho CC-WRONG, trong khi đúng phải là CC-ENG.

~~~text
Order balance                     0
Tổng receiver                     135
Sai trách nhiệm tại CC-WRONG       54
CC-ENG thiếu                       54
~~~

Order 0 và tổng 135 không phát hiện được lỗi nếu chỉ kiểm số học.

Nếu đây là lần settlement cuối cùng, không có kỳ sau và các điều kiện xử lý cho phép, phương án kiểm thử có thể là:

1. Xác định document và rule đã sử dụng.
2. Mô phỏng reversal settlement sai.
3. Sau reversal, kiểm order trở lại phần 135, CC-OPS và CC-WRONG hết phần nhận của lần bị đảo.
4. Sửa rule đúng hiệu lực theo yêu cầu sửa sai.
5. Test và update lại settlement.
6. Kiểm CC-OPS 81, CC-ENG 54 và CC-WRONG không còn phần nhận ròng của sai sót.

Chỉ thay rule hiện tại thành CC-ENG chưa đủ chứng minh 54 lịch sử đã được chuyển khỏi CC-WRONG.

Với nhiều lần settlement, phải xét thứ tự được hệ thống hỗ trợ; thường chỉ đảo được lần cuối và cần xử lý các lần sau trước khi đảo lần cũ. Không tạo một bút toán ở receiver mới mà bỏ phần receiver cũ còn thừa.

### 10.3. Nhánh C — phát hiện khoản reposting phải là 10 thay vì 15

Giữ nguồn ròng 150 và rule 60/40, nhưng hồ sơ phê duyệt xác nhận phần chung chỉ là 10. Vì RP-01 đã ảnh hưởng phần settlement, cần xét chuỗi phụ thuộc.

Trong giả định tất cả cùng kỳ, chưa có xử lý sau và chức năng cho phép, trình tự kiểm thử có thể là:

~~~text
Đảo settlement gốc:
  Order trở lại 135
  CC-OPS/CC-ENG giảm đúng phần settlement cũ

Đảo RP-01 sai 15:
  Order trở lại 150
  CC-SHARED giảm phần nhận 15

Chạy reposting đúng 10:
  Order còn 140
  CC-SHARED nhận 10

Settlement lại:
  CC-OPS = 140 × 60% = 84
  CC-ENG = 140 × 40% = 56
  Order = 0
~~~

Kết quả cuối nhánh: 10 + 84 + 56 = 150. Nếu chỉ sửa reposting mà không xem tác động đến settlement đã ghi, receiver có thể còn theo cơ sở cũ 135.

Đây là trình tự cho bộ giả định nêu trên. Trong vận hành, cần lập sơ đồ phụ thuộc, kiểm kỳ/status và mô phỏng phương án trước; không áp một chuỗi reversal mặc định cho mọi loại sai sót.

### 10.4. Sai nguồn phải được sửa đúng nghiệp vụ

Nếu FI-01 gán nhầm order hoặc MM-01 ghi sai nhận dịch vụ, phải xác định nghiệp vụ nguồn và cách sửa được hỗ trợ tại phân hệ đó. Chuyển chi phí CO có thể sửa một góc trách nhiệm nhưng không tự sửa mọi thuộc tính FI/MM của chứng từ gốc.

Người xử lý cần ghi:

| Điều cần xác định | Ví dụ câu trả lời |
|---|---|
| Sai dữ liệu nào? | Order, account, lượng, giá, kỳ hoặc receiver |
| Sai ở bước nào? | FI/MM source, activity, cycle hay settlement |
| Lịch sử nào phụ thuộc? | Các lần allocation/settlement sau nguồn |
| Phương án nguồn | Reversal, credit memo, reposting hoặc điều chỉnh được phép |
| Phương án sau nguồn | Chạy delta, reversal/re-run hoặc cách xử lý được hệ thống hỗ trợ |
| Bằng chứng kết thúc | Nguồn đúng, receiver đúng, phần sai triệt tiêu có dấu vết |

Không bắt buộc đảo mọi settlement chỉ vì có một credit memo muộn; cũng không mặc định mọi lỗi lịch sử có thể xử lý bằng delta. Quyết định phụ thuộc bản chất sai và lịch sử đang có.

### 10.5. Chạy lại allocation không mặc nhiên giống chạy lại settlement

Một cycle allocation có sender selection, base và logic repeat/reversal riêng. Không lấy quy tắc “settlement chỉ xử lý phần phát sinh mới” rồi áp cho mọi cycle fixed amount hoặc mọi chương trình phân bổ.

Trước khi chạy lại, kiểm log cũ, trạng thái các lần update/reversal và tài liệu của chức năng. Sau chạy, đối chiếu **biến động ròng của các lần** với kết quả mong đợi, không chỉ nhìn chứng từ mới nhất.

## 11. Quy trình thực hành có đầu ra kiểm chứng

### 11.1. Chuẩn bị

Thực hành trên hệ thống đào tạo đúng edition, với master và giao dịch được cấp. Các bước mô tả mục tiêu; tên màn hình cụ thể phải theo release và quyền thực tế.

| Bước chuẩn bị | Đầu ra |
|---|---|
| Chốt order và phạm vi | IO-DEMO-26, kỳ 6/2026, tổ chức, currency, ledger/valuation |
| Xác định real/statistical | Real overhead order |
| Đọc status và profile | Cho phép các giao dịch trong ca |
| Chốt dữ liệu nguồn | Sáu nhãn nguồn và giá trị đầy đủ |
| Đọc cycle reposting | 15 thuộc nhóm primary dịch vụ, receiver CC-SHARED |
| Đọc settlement rule | CC-OPS 60%, CC-ENG 40%, PER đúng hiệu lực |
| Kiểm allocation structure | Bao phủ primary 105 và secondary 30 trước settlement |
| Chốt thời điểm đối chiếu | Không có posting ngoài danh sách giữa các lần chụp số |

### 11.2. Tập hợp công cụ theo mục đích

| Mục đích | Công cụ có thể dùng |
|---|---|
| Đọc master/status | KO03 hoặc Manage Internal Orders của release |
| Sửa master trong thực hành được phép | KO02 hoặc app tương ứng |
| Đọc/sửa actual settlement rule | Settlement rule trong master hoặc Manage Settlement Rules – Internal Orders |
| Xem actual source và credit order | Order actual line items/report được cấp |
| Xem FI/MM source | Journal/accounting documents, PO history, material/service documents |
| Xem allocation | Kết quả cycle, allocation line items và log |
| Chạy settlement | Individual/collective settlement phù hợp release |
| Xem lịch sử settlement | Display Settlement Documents hoặc chức năng tương đương |

App Manage Settlement Rules – Internal Orders có phạm vi actual settlement; khả năng sửa và hạn chế theo loại/status order cần đọc đúng release. SAP nêu tại [Manage Settlement Rules – Internal Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a5c0cb745d8e42bfba04c5e2015c571f.html).

Không cố tạo thao tác trên một app không hỗ trợ chỉ vì cùng tên chức năng trong tài liệu khác release.

### 11.3. Chạy nguồn và đối chiếu trước phân bổ

Người học kiểm từng nguồn đã chuẩn bị hoặc ghi nhận trong phạm vi bài thực hành. Sau đó lập bảng:

~~~text
Tổng debit nguồn           160
Credit memo nguồn           10
Nguồn primary ròng         120
Nguồn secondary             30
Nguồn đầy đủ/order balance 150
Commitment còn mở           12, trình bày riêng
~~~

Tiêu chí đạt:

- Từng dòng có order đúng và source reference.
- Không thiếu activity/assessment.
- Không đếm MM receiving và invoice thành hai chi phí.
- Không cộng commitment vào actual.
- Không cộng statistical postings vào tổng real.
- Sign và kỳ khớp phạm vi.

Nếu báo cáo ra 140 vì thiếu AS-01, cần tìm thiếu dữ liệu thật hay thiếu bộ lọc. Không tạo thêm assessment 10 cho đến khi biết AS-01 đã tồn tại hay chưa.

### 11.4. Chạy reposting

Trước update:

- Xác nhận sender order và primary cost group.
- Xác nhận khoản 15 và receiver CC-SHARED.
- Chạy test nếu chức năng có hỗ trợ.
- Đọc lỗi/cảnh báo và kết quả từng segment.

Sau update:

~~~text
Order credit RP-01 = 15
CC-SHARED debit   = 15
Account receiver  = original service account theo thiết kế
Order balance    = 135
~~~

Giữ ID lần chạy và document/line items. Nếu test 15 nhưng update 18, cần xác định dữ liệu/thiết lập nào đã thay đổi; không sửa tay 3 ở receiver chỉ để khớp ảnh test cũ.

### 11.5. Chạy settlement

Trước test:

- Lấy balance 135 đúng thời điểm.
- Kiểm mapping primary 105, secondary 30.
- Kiểm receiver 60/40, PER, kỳ 6/2026.
- Kiểm status, kỳ, receiver master và các lần settlement trước.

Sau test và update, đối chiếu:

| Chỉ tiêu | Kỳ vọng |
|---|---:|
| Credit settlement order | 135 |
| CC-OPS nhận | 81 |
| CC-ENG nhận | 54 |
| Primary qua settlement account | 105 |
| Secondary qua settlement account | 30 |
| Order balance sau chạy | 0 |
| CC-SHARED đã nhận qua RP-01 | 15 |
| Tổng nơi chịu thuộc lô nguồn | 150 |
| Commitment còn mở | 12 |

Nếu log báo lỗi, kiểm có document ghi thật hay không. Không đổi trạng thái hồ sơ thành hoàn tất chỉ từ một dòng “chương trình đã kết thúc”.

### 11.6. Kiểm hai chiều và quyết định kết thúc

Kiểm xuôi:

~~~text
Nguồn → order → credit reposting → credit settlement → receiver
~~~

Kiểm ngược:

~~~text
Receiver → allocation/settlement document → sender order → nhóm nguồn → source document
~~~

Khi cả hai chiều khớp, vẫn cần xác định nghĩa vụ mở 12 và hóa đơn/điều chỉnh đến muộn. Kết luận phù hợp với ca gốc là: **luồng actual đã đối chiếu khớp; chưa đủ căn cứ kết thúc toàn bộ nghĩa vụ mua hàng**.

Không yêu cầu mọi profile đều phải balance 0 mới có thể đóng; đọc thiết lập cụ thể. Trong ca này 100% đã được thiết kế, nên balance 0 là tiêu chí số học cần có.

## 12. Chẩn đoán sai lệch bằng một phép kiểm có thể bác bỏ

| Dấu hiệu | Giả thuyết cần kiểm | Bằng chứng quyết định |
|---|---|---|
| Order nguồn chỉ có 120 thay vì 150 | Bộ lọc chỉ có primary cost | AC-01 20 và AS-01 10 có tồn tại không? |
| Order nguồn có 170 thay vì 150 | MM-01 20 bị đếm ở cả receiving và invoice | Accounting impact từng chứng từ |
| Tổng source debit 160 bị gọi là cost ròng | Bỏ CM-01 10 | Credit memo và dấu trong report |
| Reposting không chọn được secondary cost | Chọn sai phương pháp/nhóm nguồn | Loại cost element và phạm vi chức năng |
| Distribution/assessment từ order bị chặn | Order không phải sender hợp lệ của luồng đang chọn | Sender category của phương pháp/release |
| Settlement không bao phủ assessment | Thiếu allocation mapping | Test log và cost element group |
| Order 0, CC-ENG không nhận | Receiver lịch sử sai hoặc bộ lọc thiếu | Settlement document và rule đã dùng |
| Receiver có số tiền cao hơn kỳ vọng | Có chi phí khác hoặc lần chạy bổ sung | Lọc phần nhận từ đúng order/lần chạy |
| Account nguồn order vẫn dương | Settlement dùng account khác | Mapping sang 921100/921200 và tổng order |
| Credit order tổng 160 nhưng settlement chỉ 135 | Credit gồm nhiều loại | Tách CM 10, RP 15 và settlement 135 |
| Tổng receiver chỉ 135 thay vì lô nguồn 150 | Chỉ xem settlement, bỏ RP-01 | CC-SHARED nhận 15 |
| Order âm sau credit memo muộn | Có nguồn âm chưa xử lý tiếp | Source delta và lịch sử settlement |
| Đã sửa rule nhưng receiver cũ còn số | Lịch sử chưa được xử lý lại | Reversal/re-settlement documents |
| Order 0 nhưng PO vẫn còn | Commitment không phải balance actual | PO item và số mở 12 |
| Số khác bản chốt trước | Có posting/đảo/revaluation sau cutoff | Cầu nối biến động giữa hai lần lấy số |
| Lệch nhỏ tiền tệ | Currency/valuation/rounding khác | So cùng currency và quy tắc làm tròn |

Giả thuyết chỉ giúp chọn nơi kiểm, không là kết luận. Ví dụ order nguồn 120 có thể do report lọc secondary, nhưng cũng có thể AC-01/AS-01 chưa được ghi. Phải đọc chứng từ để phân biệt.

Với chênh do làm tròn, tiêu chí dung sai phải theo currency và quy tắc được chấp nhận, có giải thích. Không ghi một khoản “bù” vô căn cứ để ép tổng bằng nhau.

## 13. Bài tập độc lập: tập hợp và chuyển chi phí chương trình vận hành

Bài này độc lập với IO-DEMO-26 và các nhánh sửa sai. Tự lập bảng trước khi xem đáp án.

### 13.1. Dữ kiện

Real overhead order IO-OPS-26, company code VN10, controlling area A100, kỳ 8/2026. Đơn vị triệu VND; cùng currency và cơ sở đánh giá.

Giả định:

- Số dư đầu kỳ và phần thuộc bài tại các receiver bằng 0.
- Edition/release hỗ trợ các nghiệp vụ; status/profile cho phép.
- Không có thuế, ngoại tệ, doanh thu, vốn hóa, WIP hoặc nguồn khác.
- Không có statistical postings trong các số nguồn dưới đây.
- MM cost được đếm một lần, không cộng receiving với invoice như hai phát sinh.
- Chưa có kỳ sau hoặc settlement cũ.
- Một periodic reposting hợp lệ chuyển 6 từ dịch vụ primary của order sang CC-COMMON.
- Settlement PER chuyển toàn bộ phần còn lại: CC-A 75%, CC-B 25%.
- Primary và secondary dùng hai settlement accounts riêng; mọi nguồn của bài đã có mapping.
- PO của phần MM có giá trị 34, đã thực hiện 25, còn commitment 9 theo hệ thống.

Nguồn:

| Nhãn | Nguồn | Debit | Credit điều chỉnh nguồn |
|---|---|---:|---:|
| F1 | Invoice dịch vụ trực tiếp | 70 | 0 |
| M1 | Dịch vụ PO đã thực hiện và ghi nhận | 25 | 0 |
| C1 | Credit memo giảm F1 | 0 | 5 |
| G1 | Vật tư xuất dùng | 18 | 0 |
| A1 | Hoạt động nội bộ | 12 | 0 |
| S1 | Assessment vào order | 6 | 0 |

### 13.2. Yêu cầu

1. Tính debit nguồn gộp, credit điều chỉnh và nguồn ròng; tách primary/secondary.
2. Tính balance sau reposting và số tiền cần settlement.
3. Tính receiver CC-A, CC-B và CC-COMMON.
4. Lập bảng debit/credit của order để chứng minh balance cuối.
5. Tách nguồn primary/secondary còn lại vào hai settlement accounts và tính phần mỗi receiver.
6. Một người nói “đã settlement hết 126 vì chi phí nguồn 126”. Nhận định sai ở đâu?
7. Một report chỉ primary source trước reposting hiển thị 108; report nguồn đầy đủ hiển thị 126. Chênh 18 cần nối với gì?
8. Account nguồn vẫn có debit dương sau settlement qua accounts riêng. Có đủ căn cứ kết luận settlement lỗi không?
9. Order 0 nhưng commitment 9: có thể tuyên bố hết nghĩa vụ mua không?
10. Nếu thực tế CC-A nhận 90 và CC-WRONG nhận 30, chỉ kiểm tổng và balance có phát hiện lỗi không? Cần bằng chứng gì?
11. Nhánh bổ sung độc lập: sau settlement đúng, có credit memo mới 4 giảm F1 cùng kỳ; khoản reposting cố định 6 và rule 75/25 không đổi. Tính phần settlement ròng mới và receiver cuối kỳ.
12. Một người muốn nhập tay thêm 12 lên receiver vì không thấy A1 trong layout. Cần kiểm gì trước?

## 14. Đáp án tự đối chiếu

### 14.1. Nguồn và reposting

~~~text
Debit nguồn gộp = 70 + 25 + 18 + 12 + 6 = 131
Credit nguồn = 5
Nguồn ròng = 131 - 5 = 126

Dịch vụ primary ròng = 70 + 25 - 5 = 90
Vật tư primary = 18
Primary ròng = 90 + 18 = 108
Secondary = 12 + 6 = 18

Reposting ra CC-COMMON = 6
Balance trước settlement = 126 - 6 = 120
~~~

Không cộng commitment 9 vào 120 cần settlement. Commitment chưa trở thành actual trong dữ kiện.

### 14.2. Receiver và mapping

~~~text
CC-A nhận settlement = 120 × 75% = 90
CC-B nhận settlement = 120 × 25% = 30
CC-COMMON nhận qua reposting = 6

Tổng nơi chịu = 90 + 30 + 6 = 126
Order balance = 0
~~~

Theo nhóm mapping:

| Nhóm | Nguồn còn trước settlement | CC-A 75% | CC-B 25% |
|---|---:|---:|---:|
| Primary | 108 − 6 = 102 | 76,50 | 25,50 |
| Secondary | 18 | 13,50 | 4,50 |
| **Tổng** | **120** | **90** | **30** |

Cầu nối tại order:

~~~text
Debit nguồn gộp            131
- Credit memo nguồn         5
- Credit reposting          6
- Credit settlement       120
= Balance                   0
~~~

Settlement là 120, không phải 126. Khoản 6 đã chuyển bằng reposting. Báo cáo toàn bộ nơi nhận phải gồm cả 6, nhưng không đổi tên nó thành settlement.

### 14.3. Chênh primary và secondary

Report primary source 108 cộng hoạt động 12 và assessment 6 bằng nguồn đầy đủ 126.

Nếu hai report thực tế không khớp như phép nối này, kiểm AC/A1 và S1, phạm vi account, kỳ và real/statistical. Không mặc định một report “FI” luôn bỏ secondary; phải xem định nghĩa của report cụ thể.

Với settlement accounts riêng, nguồn có thể còn debit và settlement accounts có credit đối ứng. Cần kiểm mapping và tổng order; không yêu cầu từng account nguồn về 0.

### 14.4. Commitment và receiver sai

Order balance 0 không chứng minh commitment 9 đã hết. PO còn phần nghĩa vụ mở cần được xác nhận thực hiện hoặc hủy hợp lệ.

Nếu CC-A 90 và CC-WRONG 30, tổng 120 vẫn cân và order vẫn 0. Phải so receiver trên document với rule/phê duyệt; cần lịch sử rule, update document và các reversal/re-run liên quan. Chỉ sửa master hôm nay không tự triệt tiêu phần nhận sai 30 lịch sử.

### 14.5. Nhánh credit memo bổ sung

Nhánh này bắt đầu từ kết quả settlement đúng và không cộng với một tình huống sai receiver.

~~~text
Nguồn ròng mới = 126 - 4 = 122
Reposting cố định vẫn = 6
Settlement ròng cần có = 122 - 6 = 116
Đã settlement = 120
Delta điều chỉnh = -4

CC-A giảm = 4 × 75% = 3
CC-B giảm = 4 × 25% = 1

CC-A nhận ròng cuối = 90 - 3 = 87
CC-B nhận ròng cuối = 30 - 1 = 29
CC-COMMON vẫn = 6
Tổng cuối = 87 + 29 + 6 = 122
~~~

Kết quả cần được xác nhận bằng test và document theo chức năng được hỗ trợ. Trên order, điều chỉnh settlement âm tạo tác động ngược với settlement ban đầu để xử lý nguồn credit mới; không giữ cách diễn giải “mọi settlement đều credit sender” cho nhánh này.

### 14.6. Không nhập “bù” một chi phí chưa xác định thiếu

A1 12 đã nằm trong nguồn ròng 126. Nếu layout không hiện, có thể đang lọc secondary accounts hoặc loại nghiệp vụ. Kiểm source document, sender/receiver, account, kỳ và dấu trước.

Chỉ khi xác định có sai/thiếu chứng từ mới chọn nghiệp vụ sửa phù hợp. Nhập thêm 12 vì không thấy một cột có thể làm công việc bị tính hai lần.

## 15. Tiêu chí nghiệm thu và mẫu bàn giao

### 15.1. Một hồ sơ đối chiếu đạt yêu cầu

| Lớp kiểm | Điều kiện cần có |
|---|---|
| Nguồn | Từng FI/MM/CO source và điều chỉnh được nối đúng order |
| Tính đủ | Primary, secondary, credit, reversal không bị bỏ sót |
| Phân bổ | Sender/receiver, base và kết quả ròng đúng phê duyệt |
| Settlement | Đúng rule, mapping, kỳ, receiver và giá trị ghi thật |
| Số dư | Có cầu nối đầu kỳ + debit − credit đến cuối kỳ |
| Receiver | Phần nhận của từng bước được lọc riêng và tổng khớp miền đối chiếu |
| Lịch sử | Các lần reversal/re-run giải thích được, không chỉ chứng từ cuối |
| Nghĩa vụ mở | PO/commitment và hóa đơn muộn có người xác nhận |
| Phạm vi | Edition, currency, ledger/valuation, thời điểm và statistical rõ |
| Kết luận | Nêu phần đã khớp và phần chưa đủ căn cứ kết thúc |

Với ca IO-DEMO-26, tiêu chí số học là nguồn ròng 150, reposting 15, settlement 135, receiver 15/81/54 và order balance 0. Commitment 12 còn mở phải được báo riêng. Không biến kết luận luồng actual đã khớp thành xác nhận mọi nghĩa vụ đã hoàn tất.

### 15.2. Mẫu bàn giao ngắn

~~~text
Order / công việc:
Edition, release:
Company code, controlling area:
Kỳ, ngày chốt, currency type/currency, ledger/valuation:

Nguồn:
  Debit gộp:
  Credit điều chỉnh:
  Primary ròng:
  Secondary ròng:
  Tổng ròng:
  Chứng từ FI/MM/CO và phạm vi loại trừ:

Allocation/reposting:
  Phương pháp, cycle/segment:
  Sender/receiver và account:
  Base/quy tắc đã phê duyệt:
  Giá trị ròng, update/reversal documents:

Settlement:
  Rule, tỷ lệ, type và hiệu lực:
  Profile, allocation/source structure:
  Cơ sở trước settlement:
  Giá trị ròng đã settlement:
  Receiver và account:
  Test/update/reversal history:

Đối chiếu:
  Opening + debit - credit = closing:
  Tổng receiver trong miền kiểm:
  Sai lệch và cầu nối:
  Real/statistical và gross/net:

Hoàn tất:
  Commitment/PO mở:
  Hóa đơn hoặc điều chỉnh còn chờ:
  Việc đã xác minh:
  Việc cần xử lý, người phụ trách và thời hạn:
~~~

Giá trị của hồ sơ nằm ở khả năng đi xuôi và đi ngược qua từng bước. Khi nguồn, credit và receiver đều có dấu vết, người kiểm tra mới có thể phân biệt một order đã được đối chiếu đầy đủ với một order chỉ vừa có số dư bằng 0.
