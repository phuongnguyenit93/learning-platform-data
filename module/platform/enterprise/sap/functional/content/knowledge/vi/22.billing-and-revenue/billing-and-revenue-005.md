# Phân biệt tạo billing document với việc chuyển thành công sang kế toán

## 1. Mục tiêu và phạm vi bài học

Có số billing document chứng minh chứng từ billing đã được lưu. Điều đó chưa đủ để kết luận đã tạo journal entry, đã ghi nhận khoản phải thu, đã gửi hóa đơn cho khách hoặc đã thu tiền. Người làm SAP Functional cần xác định từng mốc bằng trạng thái và chứng từ tương ứng.

Trong chương **Billing và doanh thu**, bài này tập trung vào ranh giới giữa tạo billing document ở Sales và post dữ liệu sang Financial Accounting. Trọng tâm là đọc đúng kết quả, xử lý chứng từ còn chờ hoặc gặp lỗi, rồi đối chiếu dữ liệu billing với bút toán và công nợ.

Sau bài học, người học có thể:

- Phân biệt lưu billing, release/post to accounting, output và clearing.
- Xác định billing có liên quan kế toán và cơ chế chuyển tự động hay thủ công.
- Đọc posting status cùng chứng từ kế toán thay vì chỉ nhìn lifecycle status.
- Phân loại lỗi dữ liệu, pricing, account determination, thuế, kỳ, quyền và tích hợp.
- Đối chiếu net, tax, gross, khách hàng, ngày, tiền tệ và các chiều hạch toán.
- Xử lý lại đúng billing document sau khi sửa nguyên nhân, tránh tạo nghĩa vụ trùng.
- Giải thích việc hủy trước post, hủy sau post và ảnh hưởng tới báo cáo ròng.

Các tình huống trong bài là dữ liệu đào tạo độc lập. Ca chính dùng billing bán hàng thông thường, FI-AR trong cùng môi trường ghi sổ, không có contract accounting, invoice list, external finance hoặc cơ chế ghi nhận doanh thu đặc thù. Những ngoại lệ này được nêu riêng để tránh áp quy tắc của ca đơn giản cho mọi triển khai.

Tỷ lệ thuế và bút toán trong ví dụ chỉ phục vụ số học; không phải hướng dẫn thuế hoặc chuẩn mực kế toán của một quốc gia. Tên tài khoản là nhãn minh họa, không phải số tài khoản SAP bắt buộc.

## 2. Bốn mốc cần kiểm chứng riêng

SAP mô tả billing document là nguồn dữ liệu cho Financial Accounting. Billing có thể được tạo thủ công, tự động hoặc theo batch, và quá trình tích hợp tiếp tục chuyển dữ liệu sang kế toán theo điều kiện của hệ thống. [SAP Learning — Executing the Billing Process and the Integration to SAP S/4HANA Finance](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-billing-process-and-the-integration-to-sap-s-4hana-finance_e2dd5db3-73c3-4cda-8ad5-1e7f39f04fba)

| Mốc | Câu hỏi được trả lời | Bằng chứng trọng tâm | Chưa chứng minh |
| --- | --- | --- | --- |
| Tạo billing document | Chứng từ Sales đã được lưu với dữ liệu nào? | Số billing, header/item, nguồn và trạng thái | Có journal entry được post |
| Post/release sang kế toán | Dữ liệu billing đã được ghi nhận trong kế toán chưa? | Posting status, tham chiếu và journal entry phù hợp | Khách đã nhận output hoặc đã trả tiền |
| Output/phát hành qua kênh được chọn | Hóa đơn được tạo đầu ra và chuyển theo quy trình nào? | Output item, kênh, trạng thái truyền/nhận nếu có | Kế toán và thanh toán đều hoàn tất |
| Thu tiền và clearing | Khoản phải thu đã được xử lý thanh toán thế nào? | Chứng từ thanh toán, customer item và clearing | Mọi dịch vụ hoặc nghĩa vụ kinh doanh khác đã hoàn thành |

Trong một quy trình tự động thuận lợi, các mốc đầu có thể diễn ra gần như đồng thời. Khi lỗi xảy ra hoặc có posting block, chúng tách ra rõ ràng. Cần hiểu từng mốc ngay cả khi người dùng chỉ nhấn một nút.

### 2.1. Các câu nói dễ gây hiểu nhầm

| Câu nói | Cách diễn giải cần kiểm chứng |
| --- | --- |
| “Invoice đã tạo rồi” | Billing đã lưu hay journal entry cũng đã post? |
| “Đã chuyển rồi” | Đã gửi request, đã xử lý thành công hay đã tìm thấy chứng từ đích? |
| “Chứng từ đã Completed” | Status của ứng dụng nào, loại billing nào, có liên quan FI không? |
| “Đã có PDF” | Preview hay output cuối; accounting status đang thế nào? |
| “Không còn ở due list” | Nguồn đã được billing; cần xem billing đó đã post chưa |
| “Job chạy xanh” | Job hoàn tất kỹ thuật hay mọi billing trong job đều được post? |
| “Không thấy open item” | Chưa post, sai bộ lọc, sai khách hay item đã được clear? |

Một biên bản nên viết: “Billing B-A đã lưu, chưa post FI do lỗi account determination, chưa có journal entry liên quan tại thời điểm 10:15.” Câu này rõ hơn “invoice lỗi”.

### 2.2. PGI và billing cũng là hai lần kiểm tra khác nhau

Trong luồng bán hàng tồn kho thông thường của bài:

~~~text
PGI:       kiểm tra xuất tồn và giá vốn
Billing:   kiểm tra chứng từ yêu cầu thanh toán
Post FI:   kiểm tra khoản phải thu, doanh thu/đích ghi nhận và thuế theo thiết kế
Payment:   kiểm tra tiền nhận và clearing
~~~

Có material document PGI và bút toán giá vốn không chứng minh invoice đã post. Ngược lại, một billing có cơ chế ghi sổ riêng không được dùng để suy hàng đã được xuất trong mọi loại quy trình.

## 3. Cơ chế post tự động và thủ công

### 3.1. Tạo billing có thể kèm post tự động

SAP nêu billing data có thể được tự động chuyển sang Financial Accounting khi tạo billing, nhưng cũng có thể thiết lập để post thủ công hoặc chặn posting ở cấp chứng từ theo phạm vi chức năng. [SAP Help — Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7269b753128eb44ce10000000a174cb4.html)

Vì vậy, sau thao tác Create, kết quả có thể là:

- Billing đã tạo và journal entry cũng đã post.
- Billing đã tạo, đang chờ bước post có chủ đích.
- Billing đã tạo nhưng lần post tự động thất bại.
- Billing đã tạo thuộc loại không cần post FI.
- Trong tích hợp đặc thù, dữ liệu được gửi theo luồng và bằng chứng đích khác ca cùng hệ thống.

Không phân loại hai tình huống “chờ kiểm soát” và “lỗi post” vào một nguyên nhân duy nhất chỉ vì cùng chưa có journal entry.

### 3.2. Posting block có thể là kiểm soát hợp lệ

Posting block có thể phục vụ bước kiểm tra dữ liệu trước ghi sổ. Khi đó chứng từ đã tạo nhưng chưa post là trạng thái vận hành dự kiến, với người chịu trách nhiệm và thời hạn rõ ràng.

Cần phân biệt block với lỗi tự phát. Trước khi gỡ block, xác định ai được phê duyệt và điều kiện nào cần hoàn tất. Không tự xóa block chỉ để tăng tỷ lệ chứng từ đã post.

### 3.3. Release to accounting là hành động tạo kết quả kế toán

Trong ứng dụng phù hợp, người dùng có thể post bằng Manage Billing Documents hoặc Change Billing Documents. SAP mô tả khi thành công, posting status ở billing là C và journal entry đã được tạo; khi thất bại, hệ thống cung cấp lý do không chuyển được. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html)

Mã C ở đây thuộc posting status trong phạm vi tài liệu này. Không dùng chữ C như một trạng thái “hoàn tất” chung cho mọi field ở mọi ứng dụng.

Người kiểm tra phải đọc lại sau hành động. “Đã nhấn Release” là lịch sử thao tác; “có journal entry được post và đối chiếu đúng” là kết quả.

### 3.4. Có thể xử lý theo job nhưng vẫn phải kiểm tra từng chứng từ

Schedule Billing Release cho phép lập lịch post các billing document còn cần xử lý theo điều kiện chọn. Nó giúp tự động hóa thao tác release, không thay việc sửa nguyên nhân lỗi. [SAP Help — Schedule Billing Release](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/f76ac64159514ed698e5f2921c7b19d5.html)

Job có thể kết thúc trong khi một số chứng từ vẫn lỗi. Báo cáo cần số được chọn, số xử lý, số thành công, số lỗi và số bỏ qua theo log thực tế. Không dựa duy nhất vào màu trạng thái job.

## 4. Đọc đúng loại trạng thái và tính liên quan FI

### 4.1. Lifecycle status và posting status không hoàn toàn trùng nghĩa

Các ứng dụng billing có thể biểu diễn các nhóm như To be posted, Incomplete, Completed hoặc Canceled, trong khi field posting status có mã và ý nghĩa riêng. Nhãn còn phụ thuộc app/release.

Trong Manage Billing Documents, SAP nêu Completed thường đi cùng việc đã post nhưng cũng có ngoại lệ: billing không liên quan kế toán, xử lý qua invoice list hoặc qua IDoc. [SAP Help — Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html)

Với ca chính cùng hệ thống và có liên quan FI, cần đối chiếu posting status cùng journal entry. Với ngoại lệ, phải xác định đường ghi nhận đúng của luồng trước khi đánh giá “thiếu journal entry”.

### 4.2. Ma trận kết luận

| Billing đã lưu | Liên quan FI | Kết quả post | Cách kết luận |
| --- | --- | --- | --- |
| Chưa | Chưa xét | Chưa xét | Chưa qua mốc tạo billing |
| Có | Có | Chưa yêu cầu hoặc đang bị block có chủ đích | Đã tạo, đang chờ kiểm soát/post |
| Có | Có | Có lỗi, chưa tạo journal entry | Đã tạo, chuyển FI chưa thành công |
| Có | Có | Có journal entry post và dữ liệu khớp | Post FI được xác minh trong phạm vi |
| Có | Không | Không cần post | Có thể hoàn tất nghiệp vụ loại đó mà không có AR/FI tương ứng |
| Có | Theo luồng đặc thù | Cần kiểm tra hệ thống/đối tượng đích | Chưa áp kết luận của ca FI-AR cùng hệ thống |

Nếu app cho thấy status tổng hợp nhưng không có số journal entry tại một cột, chưa đủ để kết luận lỗi. Kiểm tra khả năng hiển thị, quyền, loại chứng từ và kiến trúc.

### 4.3. Pro forma là ngoại lệ dễ quan sát

Pro forma trong phạm vi thông thường là billing không liên quan accounting. Có số pro forma, giá trị và output không đồng nghĩa phát sinh khoản phải thu.

Trong bài, ca PF được định nghĩa là pro forma không liên quan FI. Kết quả mong đợi của PF là không có journal entry AR từ chính pro forma đó. Không cố release nó để biến thành invoice thương mại; phải dùng quy trình tạo chứng từ đúng loại nếu có nhu cầu billing thật.

### 4.4. Chưa post, hủy và đã đảo không được gộp vào một trạng thái

Một billing chưa bao giờ post khác billing từng post rồi đã bị hủy và có bút toán đối ứng. Trường hợp thứ hai đã có lịch sử kế toán cần được giữ và đối chiếu ròng.

Đọc document flow, chứng từ cancellation và journal entry gốc/hủy để xác định ảnh hưởng hiện tại. Không chỉ lọc invoice đang active rồi bỏ mọi chứng từ hủy khỏi báo cáo.

## 5. Những dữ liệu được kiểm tra khi chuyển sang kế toán

### 5.1. Ba nhóm đầu vào

| Nhóm | Nội dung thường phải kiểm tra | Lý do |
| --- | --- | --- |
| Billing | Loại chứng từ, partner, lượng, pricing, tax, ngày, tiền tệ | Xác định nghĩa vụ và giá trị nguồn |
| Dữ liệu chủ/cấu hình | Business partner công ty, tài khoản, account assignment, xác định tài khoản, kỳ | Cho phép tạo dòng hạch toán hợp lệ |
| Quy trình/kỹ thuật | Posting block, quyền, giao diện, job, custom validation | Xác định có được và có thể post ở mốc đó không |

Dữ liệu đầy đủ để lưu billing có thể chưa đủ để đáp ứng mọi kiểm tra kế toán. Vì vậy, một lỗi tại release không nhất thiết làm biến mất billing đã tạo.

### 5.2. Revenue account determination

SAP mô tả revenue account determination dùng dữ liệu chủ cùng thuộc tính billing để xác định tài khoản doanh thu và sales deductions theo condition technique. Có thể dùng account determination analysis để tìm bước không xác định được tài khoản. [SAP Help — Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html)

Khi có lỗi, cần đọc các yếu tố thực sự tham gia access của môi trường, ví dụ tổ chức, nhóm account assignment hoặc account key liên quan. Không mở một record tổng quát rồi gán bất kỳ tài khoản nào chỉ để qua bước post.

Phân biệt hai tình huống:

- **Không tìm được tài khoản:** cần kiểm tra dữ liệu và record xác định tài khoản.
- **Tìm được tài khoản nhưng không post được:** tài khoản hoặc dòng hạch toán có thể không đáp ứng điều kiện của FI, chẳng hạn dữ liệu bắt buộc hoặc thuế.

Một tài khoản có tồn tại không có nghĩa dùng được cho mọi nghiệp vụ và mọi company code.

### 5.3. Khách hàng và khoản phải thu

Trong ca FI-AR thông thường, dòng customer phải đúng tài khoản khách/đối tượng chịu thanh toán theo thiết kế. Customer master ở cấp company code và reconciliation account cần phù hợp.

Tài liệu SAP Learning cũng phân biệt các luồng đặc thù như cash sales hoặc payment card; không phải mọi billing đều tạo cùng một dòng customer như ca invoice bán chịu. [SAP Learning — Setting Up Account Determination](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b)

Vì vậy, ca chính nêu rõ bán chịu cho customer CUST-A. Không lấy bút toán customer của ca áp cho mọi billing type.

### 5.4. Thuế: amount và code cùng cần phù hợp

Một billing có số tax khác 0 vẫn cần tax code và dữ liệu hạch toán thuế phù hợp với tài khoản nhận. SAP mô tả ví dụ post bị chặn vì tài khoản G/L cần tax code hợp lệ nhưng billing thiếu mã phù hợp. [SAP Help — Billing Documents Blocked for Accounting](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/ab70b6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2602.500)

Không sửa tax category của tài khoản chỉ để vượt thông báo khi chưa xác nhận thiết kế. Cần kiểm tra tax condition, tax code, tài khoản và dữ liệu của nghiệp vụ; nhóm thuế/FI xác nhận cách sửa phù hợp.

### 5.5. Giá và dữ liệu không đầy đủ

Pricing chưa đầy đủ có thể ngăn post. Kiểm tra status và phân tích điều kiện giá, không chỉ tổng net đang hiển thị. Một điều kiện bắt buộc thiếu có thể được phản ánh trong incompletion hoặc log.

Nếu sửa pricing trước post, phải đối chiếu lại net/tax/gross và dữ liệu output liên quan. Không coi sửa lỗi chỉ tác động trạng thái mà không tác động giá trị.

### 5.6. Các chiều hạch toán và view chứng từ

Profit center, segment, đối tượng CO hoặc market segment cần được xác định theo thiết kế. Journal entry có thể được FI bổ sung các dòng hoặc thông tin theo ledger và document splitting.

SAP mô tả entry view và G/L reporting view có thể trình bày các dòng khác nhau, do FI bổ sung dữ liệu như ledger, tiền tệ hoặc splitting trước khi lưu Universal Journal. [SAP Help — Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html?locale=en-US)

Không kết luận post sai chỉ vì số dòng FI lớn hơn số item billing. Ngược lại, tổng cân đối không đủ chứng minh đúng profit center hoặc account assignment.

## 6. Bộ bằng chứng để xác minh post thành công

### 6.1. Bằng chứng ở billing

Ghi tối thiểu:

- Billing document và loại.
- Trạng thái lưu, lifecycle status và posting status.
- Company code, customer/payer theo phạm vi.
- Billing date, posting date hiệu lực nếu có và tiền tệ.
- Net, tax, gross.
- Posting block hoặc message lỗi hiện tại.
- Tham chiếu tới accounting document/journal entry theo chức năng được hỗ trợ.
- Cancellation/reversal liên quan nếu đã phát sinh.

Nếu có nhiều invoice do split, kiểm tra từng billing document. Một invoice trong nhóm đã post không chứng minh toàn bộ nhóm thành công.

### 6.2. Bằng chứng ở kế toán

Trong ca chính, tìm journal entry bằng liên kết từ billing hoặc tham chiếu nguồn phù hợp. Lưu khóa ít nhất gồm company code, số chứng từ và năm tài chính; thêm ledger khi đọc báo cáo theo ledger.

Đối chiếu:

| Nội dung | Kiểm tra cần làm |
| --- | --- |
| Trạng thái | Là chứng từ đã post theo quy trình, không chỉ bản xem trước/parked |
| Nguồn | Tham chiếu đúng billing, không phải PGI hoặc invoice khác |
| Ngày | Document date và posting date phù hợp dữ kiện |
| Tài khoản | Customer, doanh thu/đích ghi nhận, thuế và dòng khác đúng thiết kế |
| Số tiền | Đúng tiền tệ, dấu Nợ/Có, net/tax/gross và rounding |
| Tổ chức | Company code, profit center, segment và chiều liên quan |
| Hiệu lực | Có reversal/cancellation hoặc thay đổi nào sau post không? |

Ứng dụng Display Journal Entries cho phép xem dòng, related document, ledger và tiền tệ theo quyền và release. Cần đọc đúng view và bộ lọc. [SAP Help — Display Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4e69fcc869d94c348b4577291c7c1a09.html?local=20en-US&locale=en-US)

### 6.3. Customer line item không phải dấu hiệu duy nhất

Một invoice đã post có thể chưa xuất hiện trong danh sách **open** vì item đã được clear hoặc bộ lọc không đúng. Khi không thấy, kiểm tra all items, cleared items, company code, customer, ngày key date và tham chiếu.

Ngược lại, tìm thấy một số dư customer cùng số tiền không chứng minh nó đến từ billing đang xét. Cần khóa nguồn hoặc liên kết chứng từ để tránh ghép nhầm các invoice có giá trị bằng nhau.

SAP mô tả quy trình clearing quản lý open item và chứng từ thanh toán riêng. [SAP Help — Clearing Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a21af993466648b994144cdd15ab1a39.html)

### 6.4. Output là bằng chứng của một miền khác

Một PDF preview chứng minh hệ thống có thể biểu diễn dữ liệu ở thời điểm preview. Nó không tự chứng minh kế toán đã post hoặc email đã được giao tới người nhận.

Trong các app được SAP mô tả, posting có thể kích hoạt output theo quy trình. Điều đó không biến trạng thái post và trạng thái kênh gửi thành cùng một trạng thái. Output có thể lỗi riêng sau khi FI đã thành công.

Tài liệu Change Billing Documents lưu ý một số giá trị tax trước post trong preview có thể khác nhỏ so với final output sau post. Khi cần đối chiếu cuối, dùng dữ liệu và output đúng mốc. [SAP Help — Change Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html)

## 7. Quy trình kiểm tra từ một số billing document

### 7.1. Bước 1 — Xác định mục tiêu và kiến trúc

Hỏi mục tiêu là chứng minh đã lưu billing, đã ghi sổ FI hay đã thu tiền. Xác định FI-AR cùng hệ thống, external finance, FI-CA hoặc luồng đặc thù. Không bắt đầu bằng giả định mọi nơi phải có journal entry cục bộ cùng cách hiển thị.

### 7.2. Bước 2 — Kiểm tra billing thực tế

Mở đúng số chứng từ. Xem loại, cancellation, tính liên quan accounting và trạng thái. Ghi số tiền và tiền tệ. Nếu là pro forma không liên quan FI theo thiết kế, ghi đó là kết luận của loại chứng từ, không gọi là lỗi chuyển.

### 7.3. Bước 3 — Nếu chưa post, phân biệt chờ và lỗi

Đọc posting block, cài đặt tự động/thủ công, lịch job và log lần post. Nếu chưa hề có yêu cầu post do bước kiểm soát, giao cho chủ phê duyệt. Nếu đã post thất bại, ghi message gốc và bắt đầu phân loại nguyên nhân.

### 7.4. Bước 4 — Đọc journal entry hoặc bằng chứng đích

Nếu status cho thấy đã post, đi qua liên kết và đối chiếu dữ liệu. Nếu không thấy liên kết, kiểm tra quyền, bộ lọc, kiến trúc và các luồng invoice list/IDoc theo phạm vi.

Không dùng một dòng journal entry có cùng amount nhưng khác nguồn để đóng ca.

### 7.5. Bước 5 — Kiểm tra hiệu lực hiện tại

Đọc chuỗi billing gốc, cancellation và journal entry liên quan. Nếu đã hủy, giá trị lịch sử có thể khác giá trị ròng. Nếu đã thanh toán, line item có thể ở trạng thái cleared; đó là bước sau của invoice đã post.

### 7.6. Bước 6 — Kết luận theo từng mốc

~~~text
Billing đã tạo: có/không, số và loại
Liên quan accounting: có/không/theo luồng đặc thù
Post FI: chưa yêu cầu/chờ block/lỗi/đã xác minh
Journal entry: khóa và tham chiếu nếu áp dụng
Đối chiếu lượng/giá trị: kết quả và chênh
Hiệu lực hiện tại: còn hiệu lực/đã hủy/đã có điều chỉnh
Output: trạng thái riêng
Payment/clearing: trạng thái riêng
Bước tiếp theo và chủ xử lý:
~~~

Mẫu này tránh việc gắn một nhãn “hoàn tất” cho toàn bộ quy trình khi mới kiểm tra được một phần.

## 8. Ca thực hành A: billing đã tạo nhưng chưa có journal entry

### 8.1. Dữ kiện chung

Doanh nghiệp đào tạo bán chịu hàng cho BP-A, với tài khoản customer CUST-A trong company code C100. BP-A là payer của ca. Billing B-A được tạo từ delivery D-A đã hoàn tất điều kiện nghiệp vụ. Mã B-A và JE-A chỉ là ký hiệu đào tạo, không phải số chứng từ thực tế.

| Thuộc tính | Dữ kiện ca A |
| --- | --- |
| Billing | B-A, invoice có liên quan FI theo thiết kế ca |
| Nguồn | D-A, một item bán hàng 100 EA |
| Company code | C100 |
| Customer | CUST-A của BP-A |
| Ledger kiểm tra | 0L |
| Document currency và company code currency | VND |
| Billing date | 26/11/2026 |
| Posting date dự kiến | 26/11/2026, kỳ mở và hợp lệ trong ca |
| Giá hàng trước giảm giá | 100 EA × 120.000 VND/EA |
| Giảm giá thương mại | 5% trên giá hàng trước giảm |
| Freight tính cho khách | 200.000 VND |
| Net để tính thuế | Giá hàng trừ giảm giá cộng freight |
| Thuế minh họa | 10% net, không có làm tròn chênh lệch |
| Điều khoản thanh toán | 30 ngày theo định nghĩa ca, không có chiết khấu thanh toán |
| Credit/down payment/payment | Chưa có |
| Kế toán khác | Không có deferral, revenue accounting riêng hoặc document splitting phức tạp |
| PGI trước đó | Có chứng từ khác, chi phí xuất 7.000.000 VND |
| Tạo billing | Có posting block để kiểm tra trước release |
| Lỗi được phát hiện khi release | Thiếu mapping tài khoản freight revenue của tổ hợp dữ liệu ca |
| Quyết định xử lý | Được phê duyệt duy trì mapping đúng trong môi trường đào tạo |
| Bước sau | Release lại B-A, không tạo invoice mới |

Tỷ lệ thuế 10% chỉ là giả định số học. Ca không yêu cầu suy ra tax code, số tài khoản hoặc quy định hóa đơn thực tế.

### 8.2. Đề bài

Trước khi xem phần tự đối chiếu:

1. Tính giá hàng, giảm giá, net, tax và gross.
2. Tại thời điểm B-A vừa được lưu và còn posting block, đã phát sinh khoản phải thu từ B-A chưa theo dữ kiện ca?
3. Khi gỡ block đúng thẩm quyền nhưng release báo thiếu mapping freight account, cần giữ chứng từ nào và xử lý ở đâu?
4. Nêu bằng chứng để xác minh release sau sửa thành công.
5. Lập bút toán minh họa có tài khoản riêng cho doanh thu hàng, giảm trừ và freight revenue.
6. Giải thích vì sao chứng từ PGI 7.000.000 VND không chứng minh B-A đã post.
7. Nếu sau post khách chưa trả tiền, customer item có trạng thái gì theo giả định không có clearing khác?
8. Nếu output email lỗi sau post, có cần tạo billing thứ hai không?

### 8.3. Tự đối chiếu giá trị billing

~~~text
Giá hàng trước giảm = 100 × 120.000 = 12.000.000 VND
Giảm giá = 12.000.000 × 5% = 600.000 VND
Net = 12.000.000 − 600.000 + 200.000
    = 11.600.000 VND
Thuế minh họa = 11.600.000 × 10% = 1.160.000 VND
Gross = 11.600.000 + 1.160.000 = 12.760.000 VND
~~~

Giá trị customer phải thu theo ca sau post là gross 12.760.000 VND, không phải net 11.600.000 và cũng không phải giá vốn PGI 7.000.000 VND.

### 8.4. Dòng thời gian

| Giờ | Sự kiện | Kết luận đúng |
| --- | --- | --- |
| 10:00 | B-A được lưu, có số billing, posting block còn hiệu lực | Mốc tạo billing đã đạt; chưa có journal entry theo ca |
| 10:10 | Người có trách nhiệm duyệt dữ liệu và gỡ block | Điều kiện kiểm soát được giải quyết; chưa chứng minh post |
| 10:12 | Release B-A báo thiếu account mapping cho freight | Transfer FI chưa thành công, giữ message và khóa B-A |
| 10:25 | Chủ cấu hình duy trì mapping đã được phê duyệt | Nguyên nhân được sửa; cần release và đọc kết quả |
| 10:30 | Release lại cùng B-A thành công, journal entry được tạo | Cần đối chiếu status và JE-A |
| 10:35 | Kiểm tra customer line item, tài khoản và giá trị | Post được xác minh trong phạm vi ca |
| 10:40 | Output email gặp lỗi kênh gửi giả định | FI vẫn đã post; output cần xử lý riêng |
| 11:00 | Chưa có payment/clearing | Customer item vẫn mở theo dữ kiện |

Kết quả tại 10:12 không có nghĩa phải tạo B-A2. Một invoice mới có thể làm trùng nghĩa vụ hoặc bỏ lại nguồn/chứng từ cũ khó đối chiếu. Ca đã nêu nguyên nhân có thể sửa và release lại B-A qua chức năng hỗ trợ.

### 8.5. Bút toán minh họa khi post thành công

Giả định thiết kế dùng tài khoản riêng cho giảm trừ doanh thu và freight revenue:

| Dòng | Tài khoản minh họa | Nợ | Có |
| --- | --- | ---: | ---: |
| 1 | Customer CUST-A | 12.760.000 | 0 |
| 2 | Giảm trừ doanh thu | 600.000 | 0 |
| 3 | Doanh thu hàng bán | 0 | 12.000.000 |
| 4 | Doanh thu freight | 0 | 200.000 |
| 5 | Thuế đầu ra | 0 | 1.160.000 |
| Tổng | VND | 13.360.000 | 13.360.000 |

Kiểm tra net revenue theo mô hình ca:

~~~text
12.000.000 + 200.000 − 600.000 = 11.600.000 VND
~~~

Tổng phát sinh Nợ/Có 13.360.000 không phải gross invoice. Nó gồm cả dòng giảm trừ 600.000 bên Nợ. Không lấy tổng Nợ mọi tài khoản làm khoản phải thu.

Một thiết kế khác có thể thể hiện doanh thu ròng trực tiếp; khi đó không được vừa ghi doanh thu ròng 11.600.000 vừa ghi giảm trừ 600.000 lần nữa. Bài đã cố định thiết kế để phép đối chiếu rõ ràng.

### 8.6. Bằng chứng hoàn tất release

| Kiểm tra | Kết quả kỳ vọng |
| --- | --- |
| Billing | Vẫn là B-A, không tạo invoice thay thế ngoài quyết định |
| Posting block | Được xử lý đúng thẩm quyền, không còn ngăn post |
| Posting status | Phản ánh đã tạo journal entry theo field của ca |
| Journal entry | Có khóa thực tế tại C100/năm tài chính, tham chiếu B-A |
| Giá trị | Customer 12.760.000; net 11.600.000; tax 1.160.000 VND |
| Tài khoản | Có đúng doanh thu hàng, giảm trừ, freight và thuế theo thiết kế |
| Tổ chức và ngày | C100, ledger/tiền tệ và posting date 26/11/2026 phù hợp |
| Hiệu lực | Chưa bị cancellation/reversal |
| Customer item | Mở vì chưa có payment hoặc clearing trong ca |
| Output | Theo dõi lỗi gửi email riêng, không ghi FI thất bại |

Sau release, không chỉ kiểm tra mapping mới có tồn tại. Phải xác nhận mapping được áp đúng cho B-A, tài khoản phù hợp và các trường dữ liệu khác vẫn đúng.

### 8.7. PGI, billing và payment trong cùng ca

PGI có chi phí 7.000.000 VND là nghiệp vụ xuất tồn/giá vốn trước đó. B-A có gross 12.760.000 VND là nghĩa vụ bán chịu theo dữ kiện. Chúng có quan hệ trong chuỗi order-to-cash nhưng không phải cùng chứng từ hay cùng số tiền.

Chỉ khi post B-A thành công mới kết luận phần kế toán invoice của ca đã được ghi nhận. Chỉ khi có chứng từ payment và clearing phù hợp mới kết luận về thu tiền. Việc khách chưa trả không làm posting status của B-A trở lại “chưa post”.

## 9. Các biến thể độc lập quanh một billing đã lưu

### 9.1. Ca B — Post thành công ngay khi tạo

Dùng cùng số tiền như ca A nhưng không có block và mọi dữ liệu/cấu hình đều hợp lệ. Lưu billing có thể kèm journal entry tự động. Người kiểm tra vẫn cần đọc liên kết và số liệu; “tự động” không làm giảm yêu cầu bằng chứng.

Kết luận: tạo billing và post FI đều đạt trong cùng chuỗi thao tác, còn output và payment được kiểm tra riêng.

### 9.2. Ca C — Chờ duyệt có chủ đích

Invoice C đã lưu, net 8.000.000, tax 800.000, gross 8.800.000 VND. Posting block đang chờ kiểm tra theo quy trình, chưa có lần release.

Kết luận: đã tạo, chưa post theo kiểm soát; không báo lỗi mapping hoặc lỗi kỹ thuật khi chưa có bằng chứng. Người phụ trách cần duyệt hoặc từ chối theo quy trình và thời hạn.

### 9.3. Ca D — Dữ liệu tax không phù hợp

Invoice D có tax amount trong billing nhưng release báo tax code không hợp lệ cho tài khoản. Chưa có journal entry theo dữ kiện.

Kết luận: lưu billing đã thành công, kiểm tra FI chưa đạt. Cần kiểm tra dữ liệu thuế và tài khoản đúng chức năng, sửa qua quy trình hỗ trợ rồi post lại. Không ghi một bút toán FI thủ công có cùng tổng để “đánh dấu” invoice đã post.

### 9.4. Ca PF — Pro forma

PF có net 6.000.000, tax hiển thị minh họa 600.000, total 6.600.000 VND. PF được xác định là pro forma không liên quan accounting. Không có customer AR từ PF.

Kết luận: không có journal entry là kết quả theo thiết kế của loại chứng từ. Nếu cần invoice thật, bắt đầu đúng quy trình loại billing phù hợp, không diễn giải total PF thành khoản phải thu đã post.

### 9.5. Ca O — Output thất bại sau post

Invoice O đã post và đối chiếu đúng customer item 5.500.000 VND. Output email lỗi địa chỉ nhận. Không có cancellation hoặc payment.

Kết luận: FI đã đạt; cần sửa/lặp output theo chức năng và quyền được phép. Không tạo invoice mới để giải quyết lỗi email, vì có thể tạo nghĩa vụ trùng và số chứng từ khác.

### 9.6. Ca P — Customer item đã được clear

Invoice P đã post 2.200.000 VND rồi được thanh toán/clear đúng trước khi người kiểm tra mở danh sách open items. Bộ lọc chỉ open không hiển thị invoice.

Kết luận: không có trong open list không chứng minh chưa post. Dùng all/cleared items, tham chiếu billing và clearing để xác định lịch sử. Việc thu tiền không phải bước release lại invoice.

## 10. Ca báo cáo R: đối chiếu danh sách billing với số đã post

Ca R độc lập với B-A. Mọi giá trị trong bảng tính bằng **triệu VND** để dễ đọc. Mỗi invoice thương mại dùng thuế minh họa 10% net. Không có chênh lệch tỷ giá, rounding hoặc bút toán ngoài những dòng được nêu.

### 10.1. Dữ kiện tại cùng một thời điểm chốt

| Billing gốc | Net | Tax | Gross | Tình trạng hiện tại |
| --- | ---: | ---: | ---: | --- |
| B01 | 10 | 1 | 11 | Đã post, còn hiệu lực, customer item mở |
| B02 | 5 | 0,5 | 5,5 | Đã post, còn hiệu lực, customer item mở |
| B03 | 8 | 0,8 | 8,8 | Chưa post, posting block đang chờ duyệt |
| B04 | 4 | 0,4 | 4,4 | Chưa post, lỗi account determination đã xác nhận |
| B05 | 3 | 0,3 | 3,3 | Hủy trước khi từng post FI; có cancellation C05 |
| B06 | 6 | 0,6 | 6,6 | Pro forma không liên quan FI theo ca |
| B07 | 2 | 0,2 | 2,2 | Từng post, sau đó hủy; có cancellation C07 đã post |
| B08 | 1 | 0,1 | 1,1 | Đã post, còn hiệu lực, đã payment/clear đầy đủ |

Có thêm hai billing cancellation:

- C05 tham chiếu B05; cả cặp chưa từng tạo journal entry, không có ảnh hưởng FI.
- C07 tham chiếu B07; tạo bút toán đối ứng đầy đủ net 2, tax 0,2, gross 2,2 triệu VND theo chiều ngược.
- Cặp B07/C07 đã được đối chiếu và không còn khoản customer phải thu ròng trong phạm vi ca.
- B08 đã clear đúng 1,1 triệu; B01/B02 chưa có payment hoặc credit khác.
- Không có invoice replacement nào khác.

Trong danh sách lưu trữ có mười billing document nếu tính tám chứng từ gốc và hai cancellation. Không lấy số 10 làm mẫu số của tỷ lệ post active invoice mà chưa phân loại.

### 10.2. Đề bài

1. Tính tổng giá trị tám billing gốc đã lưu.
2. Loại pro forma và các cặp đã hủy để xác định invoice thương mại active còn liên quan post.
3. Tính phần active đã post và phần active chưa post.
4. Phân biệt tồn đọng chờ duyệt với tồn đọng lỗi.
5. Tính giá trị FI ròng từ lịch sử invoice đã post và cancellation đã post.
6. Tính customer receivable còn mở theo dữ kiện.
7. Tính tỷ lệ post theo số chứng từ active và theo gross active.
8. Giải thích vì sao gross đã lưu 42,9 không được gọi là khoản phải thu đã ghi sổ.

### 10.3. Tự đối chiếu tổng đã lưu

~~~text
Net tám billing gốc
= 10 + 5 + 8 + 4 + 3 + 6 + 2 + 1
= 39 triệu VND

Tax tám billing gốc = 3,9 triệu VND
Gross tám billing gốc = 42,9 triệu VND
~~~

42,9 là tổng gross của tám đối tượng gốc trong bảng, có cả pro forma, chưa post và đã hủy. Nó không phải tổng FI active hoặc số còn phải thu.

Nếu cộng cancellation vào tổng mà không quy định dấu, báo cáo còn dễ sai hơn. Phải xác định đang đếm đối tượng, đo giá trị gốc hay đo tác động ròng.

### 10.4. Invoice thương mại active có liên quan post

Tập đúng là B01, B02, B03, B04 và B08: năm invoice.

~~~text
Net active = 10 + 5 + 8 + 4 + 1 = 28 triệu VND
Tax active = 2,8 triệu VND
Gross active = 30,8 triệu VND
~~~

B05 và B07 đã hủy nên không nằm trong active set; B06 không liên quan FI. Việc loại khỏi active set không có nghĩa xóa lịch sử chứng từ.

### 10.5. Phần đã post và còn chờ

| Nhóm active | Chứng từ | Net | Tax | Gross |
| --- | --- | ---: | ---: | ---: |
| Đã post | B01, B02, B08 | 16 | 1,6 | 17,6 |
| Chờ kiểm soát | B03 | 8 | 0,8 | 8,8 |
| Lỗi cần xử lý | B04 | 4 | 0,4 | 4,4 |
| Tổng active | Năm invoice | 28 | 2,8 | 30,8 |

Kiểm tra:

~~~text
17,6 đã post + 8,8 chờ + 4,4 lỗi = 30,8 triệu VND
~~~

Tỷ lệ post theo số active invoice là 3/5 = 60%. Tỷ lệ theo gross active là 17,6/30,8 ≈ 57,14%. Hai tỷ lệ khác nhau vì các chứng từ có giá trị khác nhau. Ghi tên chỉ tiêu và mẫu số để tránh báo cáo mâu thuẫn giả.

Không tính pro forma là lỗi post. Không tính chứng từ đã hủy như một invoice còn phải đưa sang FI.

### 10.6. Kiểm tra FI ròng từ lịch sử

Các invoice gốc đã từng post là B01, B02, B07 và B08:

~~~text
Gross FI gốc = 11 + 5,5 + 2,2 + 1,1 = 19,8 triệu VND
Trừ gross cancellation C07 = 2,2 triệu VND
Gross FI ròng = 17,6 triệu VND

Net FI ròng = 10 + 5 + 2 + 1 − 2 = 16 triệu VND
Tax FI ròng = 1,6 triệu VND
~~~

B05/C05 không tạo FI nên không ghi thêm một khoản cộng hoặc trừ 3,3 vào sổ FI của ca. C07 phải được tính theo chiều đối ứng, không cộng dương vào gross đã post.

Kết quả FI ròng 17,6 khớp phần active đã post. Đây là cầu nối để giải thích chênh lệch với tổng billing gốc 42,9.

### 10.7. Customer item còn mở

B08 đã payment/clear 1,1 triệu; B01/B02 còn mở. Theo các giả định không có nghiệp vụ khác:

~~~text
Khoản phải thu mở
= 17,6 đã post ròng − 1,1 đã clear
= 16,5 triệu VND

Kiểm tra theo item mở = B01 11 + B02 5,5 = 16,5 triệu VND
~~~

Không lấy net revenue 16 triệu làm open AR; AR của invoice có cả tax theo ca. Không báo B08 chưa post chỉ vì nó không nằm trong bộ lọc open items.

### 10.8. Cầu nối toàn bộ báo cáo

| Chỉ tiêu | Gross triệu VND | Ý nghĩa |
| --- | ---: | --- |
| Tám billing gốc đã lưu | 42,9 | Tổng đối tượng gốc, nhiều trạng thái |
| Trừ pro forma B06 | −6,6 | Không liên quan FI trong ca |
| Trừ B05 đã hủy trước post | −3,3 | Không còn nghĩa vụ active |
| Trừ B07 đã hủy sau post | −2,2 | Bù bởi C07 khi đọc lịch sử FI |
| Active liên quan post | 30,8 | Tập còn hiệu lực cần đánh giá post |
| Trừ B03 chưa post | −8,8 | Chờ kiểm soát |
| Trừ B04 chưa post | −4,4 | Lỗi account determination |
| FI active đã post ròng | 17,6 | Khớp lịch sử gốc/hủy |
| Trừ B08 đã clear | −1,1 | Bước payment/clearing |
| Customer AR còn mở | 16,5 | B01 và B02 |

Các dòng trừ của cầu nối là cách phân loại báo cáo, không phải bút toán mới. Đừng dùng bảng này để tạo thêm một journal entry giảm các khoản đã được hệ thống hủy hoặc clear.

## 11. Phân loại lỗi release để giao đúng nhóm

### 11.1. Ma trận nguyên nhân

| Triệu chứng hoặc message | Kiểm tra ưu tiên | Nhóm phối hợp |
| --- | --- | --- |
| Có posting block | Mục đích block, phê duyệt và trạng thái | Billing owner, SD |
| Billing incomplete | Trường bắt buộc, pricing và incompletion/log | SD/pricing, chủ dữ liệu |
| Không xác định revenue account | Dữ liệu access, account assignment và record | SD account determination, FI |
| Tài khoản được tìm thấy nhưng bị từ chối | Company code, trạng thái G/L, field requirement, tax | FI và chủ cấu hình liên quan |
| Customer chưa đủ dữ liệu công ty | BP/customer company code, reconciliation và điều kiện | Chủ dữ liệu customer, FI-AR |
| Tax code không phù hợp | Tax condition/code, tài khoản và dữ liệu nghiệp vụ | Thuế, SD pricing, FI |
| Kỳ không cho post | Posting date hiệu lực và kỳ của đối tượng | FI và chủ nghiệp vụ |
| Thiếu account assignment | Nguồn dẫn xuất, dữ liệu và validation | CO/FI, SD |
| Thiếu quyền | Vai trò thực tế và hành động release | Quản trị quyền, chủ quy trình |
| Accounting interface lỗi | Log đầy đủ, dữ liệu, enhancement và kết nối nếu có | Tích hợp/developer, SD/FI |
| Payment card thiếu authorization trong luồng đặc thù | Thiết kế thanh toán và thông tin ủy quyền | Payment process owner |
| Không có message rõ sau timeout | Status và journal entry thực tế trước retry | SD/FI, vận hành kỹ thuật |

Thông báo là bằng chứng đầu tiên, chưa chắc là nguyên nhân cuối. Ví dụ account determination thất bại có thể do dữ liệu nguồn không đúng, không chỉ thiếu record cấu hình.

### 11.2. Kiểm tra trước khi sửa dữ liệu chủ

Nếu customer account assignment group hiện tại đã đúng nhưng billing được tạo trước thay đổi, cần xem giá trị thực trong billing. Không giả định cập nhật master data hôm nay tự sửa mọi chứng từ đã lưu.

Tương tự, nếu tài khoản được chọn không như mong muốn, đọc analysis và các giá trị access thực tế. Đừng thêm một mapping rất rộng mà chưa biết vì sao nguồn đang mang tổ hợp sai.

### 11.3. Không dùng bút toán tay để thay kết quả release

Một journal entry thủ công có cùng amount nhưng không có quan hệ nghiệp vụ đúng không làm billing chuyển thành đã post. Nếu sau đó billing được release, có thể ghi trùng AR/doanh thu hoặc tạo lệch giữa SD và FI.

Nếu nghiệp vụ cần adjustment thủ công trong tình huống đặc biệt, đó là quyết định riêng có thiết kế đối soát và thẩm quyền, không phải cách mặc định sửa lỗi release. Ca đào tạo dùng sửa nguyên nhân rồi post chính billing qua chức năng hỗ trợ.

### 11.4. Không tạo billing mới chỉ để thử lại

Khi B04 đã tồn tại và chưa post, trước hết xác định có thể sửa và release lại không. Tạo invoice mới mà bỏ B04 lại có thể dẫn tới:

- Hai chứng từ yêu cầu thanh toán cho cùng nguồn.
- Nguồn không còn lượng mở hoặc xuất hiện trạng thái khó giải thích.
- Output của một bản đã tới khách nhưng bản khác mới được ghi sổ.
- Khó đối chiếu cancellation/rebilling về sau.

Nếu dữ liệu sai không thể sửa ở trạng thái hiện tại, dùng quy trình cancellation và tạo lại được phép, giữ quan hệ nguồn và chứng từ sau. Không tự xóa lịch sử hoặc sửa bảng trạng thái.

## 12. Retry, xử lý hàng loạt và tích hợp

### 12.1. Sau timeout, kết quả là chưa được xác định

Khi thao tác release không trả kết quả, tra lại billing và journal entry trước. Có thể post đã thành công nhưng phản hồi màn hình bị mất. Không dùng việc màn hình chưa có thông báo làm bằng chứng chưa ghi sổ.

Quy trình:

1. Ghi billing và thời điểm yêu cầu.
2. Đọc lại posting status và message/log.
3. Tìm journal entry bằng tham chiếu nguồn.
4. Kiểm tra hiệu lực/reversal nếu có.
5. Chỉ xử lý lại khi biết bước trước chưa hoàn tất và chức năng cho phép.
6. Sau xử lý lại, xác nhận không có nghĩa vụ hoặc bút toán trùng.

### 12.2. Action API cũng có cùng yêu cầu kiểm tra kết quả

SAP cung cấp hành động Post to Accounting cho Billing Document API trong phạm vi API tương ứng. Hành động này dùng billing hiện có để tạo journal entry và cập nhật status khi thành công. [SAP Help — Post to Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/d174f0e5b5ce4302a538fb724a7d3aa8.html?q=NEO01)

Bài không yêu cầu chạy API. Nếu triển khai tích hợp, cần dùng phiên bản API, quyền và cơ chế lỗi đúng tài liệu. Một HTTP request đã gửi không thay bằng chứng journal entry đã được ghi nhận.

Đặc biệt, đừng chuyển sang API tạo invoice mới khi mục tiêu là post invoice đã tồn tại. Hai hành động có đối tượng và ảnh hưởng khác nhau.

### 12.3. Một batch có thể thành công một phần

Giả định job chọn mười billing: tám post thành công, một chờ block, một account error. Kết luận là tám thành công, hai chưa post theo hai nguyên nhân, không phải mười thành công chỉ vì job kết thúc.

Lưu log ở cấp chứng từ và khóa accounting tương ứng. Khi chạy lại, chọn đúng tập còn chờ/lỗi theo quy trình; không tạo lại tám invoice đã thành công.

### 12.4. External finance, IDoc và FI-CA cần đường bằng chứng riêng

Trong luồng gửi sang hệ thống tài chính khác, việc phát dữ liệu tại nguồn và việc post tại đích có thể tách thời điểm. Cần khóa liên hệ, trạng thái kỹ thuật, phản hồi ứng dụng và chứng từ đích.

Không đòi một cột local journal entry phải có dữ liệu trong mọi kiến trúc. Tài liệu ứng dụng SAP cũng nêu các trường hợp hiển thị/luồng khác khi xử lý qua IDoc, FI-CA hoặc external finance. [SAP Help — Functional Details: Manage Billing Documents, Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?q=pro+forma+invoice+)

Nhưng khác kiến trúc không miễn yêu cầu xác minh. Hồ sơ phải chỉ ra hệ thống nào giữ nghĩa vụ kế toán và bằng chứng nào xác nhận nó đã post, thay vì coi “đã gửi IDoc” là kết quả cuối.

## 13. Billing date, posting date và kỳ báo cáo

### 13.1. Ngày lưu không quyết định mọi báo cáo kế toán

Cần phân biệt:

| Mốc | Câu hỏi cần trả lời |
| --- | --- |
| Ngày/giờ tạo billing | Chứng từ Sales được lưu lúc nào? |
| Billing date | Ngày billing được ghi trên chứng từ là gì? |
| Ngày/giờ release | Yêu cầu post hoặc lần post được thực hiện lúc nào? |
| Posting date | Journal entry thuộc ngày và kỳ ghi sổ nào? |
| Document date | Ngày chứng từ được đưa vào journal entry là gì? |
| Key date của customer report | Khoản mở/đã clear được đánh giá đến thời điểm nào? |
| Ngày output | Kênh phát hành xử lý đầu ra lúc nào? |
| Clearing date | Công nợ được clear ngày nào? |

Một invoice lưu ngày 30/11 nhưng release ngày 02/12 không tự chứng minh posting date là 02/12. Đọc ngày hiệu lực trên journal entry và cấu hình/chức năng đang dùng.

### 13.2. Ngày mặc định và deviating posting date

Trong phạm vi SAP S/4HANA Cloud Public Edition được mô tả, billing date mặc định được dùng làm posting date và document date cho FI. Chức năng được hỗ trợ cho phép đặt deviating posting date trước khi billing được post; khi dùng, posting date có thể khác billing date, còn document date vẫn theo billing date. [SAP Help — Important Information for Changing Specific Fields](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/3f317b1c6490448db7715850424a49f6.html)

Không giả định tính năng này có ở mọi release hoặc mọi app. Đừng đổi ngày để vượt lỗi kỳ mà chưa có quyết định nghiệp vụ và điều kiện cho phép. Bài chỉ giải thích cách đọc kết quả, không cho phép thay đổi kỳ tùy ý.

### 13.3. Ca D1: tạo và release ở hai ngày

Ca độc lập có billing date 30/11/2026, net 10.000.000, tax 1.000.000, gross 11.000.000 VND. Billing lưu ngày 30/11, release ngày 02/12. Hệ thống ca dùng billing date cho FI và kỳ 11 được phép ghi.

Kết quả mong đợi theo dữ kiện: posting date 30/11, nghiệp vụ thuộc kỳ 11 theo năm tài chính dương lịch của ca. Báo cáo thao tác release tháng 12 vẫn có thể liệt kê chứng từ, nhưng đó là tiêu chí thời gian khác.

Nếu chỉ nhìn ngày người dùng nhấn release rồi đưa doanh số kế toán vào tháng 12, báo cáo có thể sai phạm vi.

### 13.4. Ca D2: có deviating posting date hợp lệ

Ca D2 độc lập giữ billing date 30/11 nhưng được thiết kế và cho phép dùng posting date 01/12. Hệ thống hỗ trợ chức năng và chưa post khi thiết lập. Không có quy tắc nghiệp vụ khác ngoài dữ kiện.

Khi post, phải đọc journal entry có posting date 01/12 và document date 30/11 theo chức năng của ca. Đừng sửa billing date chỉ để ép bằng posting date nếu mục tiêu là giữ hai ý nghĩa ngày riêng.

Payment terms/baseline và hạn thanh toán cần đọc từ dữ liệu thực, không suy chúng tự dịch cùng posting date. Nguồn SAP nêu payment terms tiếp tục được xử lý theo billing date trong chức năng deviating date được mô tả.

### 13.5. Ca FX: hai phương án tỷ giá không phải hai bút toán cùng lúc

Ca FX độc lập dùng document currency USD, gross 1.100 USD gồm net 1.000 và tax minh họa 100 USD. Company code currency là VND.

Giả định:

- Phương án ngày A có accounting rate 25.000 VND/USD.
- Phương án ngày B có accounting rate 25.200 VND/USD.
- Không có tỷ giá cố định thủ công hoặc rounding đáng kể.
- Đây là hai phương án thay thế, không phải hai lần post cùng invoice.

~~~text
Gross quy đổi phương án A = 1.100 × 25.000 = 27.500.000 VND
Gross quy đổi phương án B = 1.100 × 25.200 = 27.720.000 VND
Chênh giữa hai phương án = 220.000 VND
~~~

Chênh 220.000 không tự là một bút toán lãi/lỗ tỷ giá đã phát sinh. Nó là chênh giữa hai kết quả giả định do ngày/tỷ giá khác. Tài liệu SAP nêu thay posting date có thể đổi ngày xác định accounting exchange rate nếu không có tỷ giá thủ công được cố định ở nguồn.

Khi đối chiếu, không so gross 1.100 USD trực tiếp với 27.500.000 VND rồi gọi là chênh. Chốt currency type và rate của chứng từ thực tế.

## 14. Post thành công và ghi nhận doanh thu không phải mọi lúc đồng nghĩa

### 14.1. Ca chính là luồng đơn giản có doanh thu tại invoice

Ca A cố định bút toán vào doanh thu hàng và freight, giảm trừ và tax. Trong phạm vi đó, kiểm tra post đồng thời kiểm tra những tài khoản doanh thu được thiết kế.

Điều này không phải kết luận mọi billing đều ghi ngay toàn bộ net vào doanh thu đã được ghi nhận. Có thể có quy trình sử dụng tài khoản deferred revenue, contract liability hoặc sự kiện kế toán khác tùy triển khai.

### 14.2. Ca DR độc lập

Ca DR giả định một hợp đồng được cấu hình hợp lệ để billing trước giai đoạn ghi nhận doanh thu. Invoice gross 22.000.000 VND gồm net 20.000.000 và tax minh họa 2.000.000. Thiết kế ca post:

~~~text
Nợ Customer:                       22.000.000 VND
    Có Tài khoản nghĩa vụ hợp đồng:20.000.000 VND
    Có Thuế đầu ra:                2.000.000 VND
~~~

Bút toán được nêu như dữ kiện của ca, không phải hướng dẫn cấu hình hoặc đánh giá chuẩn mực. Kết luận có thể là “invoice đã post thành công” trong khi “20 triệu đã được ghi nhận vào doanh thu” chưa đúng với thiết kế này.

Muốn kết luận về revenue recognition cần bằng chứng của quy trình đó. Không dùng việc không thấy doanh thu trên tài khoản kỳ vọng của ca A để gọi DR là lỗi khi ca DR có mô hình khác.

### 14.3. Hai câu hỏi cần hỏi riêng khi nghiệm thu

1. Dữ liệu billing đã được post vào đúng chứng từ và đúng tài khoản theo thiết kế chưa?
2. Doanh thu của nghiệp vụ được ghi nhận theo quy trình, kỳ và điều kiện nào?

Bài này giải quyết câu hỏi thứ nhất và chỉ ra giới hạn đối với câu hỏi thứ hai. Khi scope nghiệm thu bao gồm revenue recognition, phải bổ sung ca và bằng chứng chuyên biệt.

## 15. Cancellation trước post và sau post

### 15.1. Hủy trước khi từng post FI

Nếu billing chưa từng post và được hủy qua chức năng hợp lệ, có thể tồn tại billing gốc cùng cancellation nhưng không có journal entry nào cho cặp đó. Trong chức năng ứng dụng được SAP mô tả, cả hai có posting status E khi không cần post do hủy trước khi chuyển FI. [SAP Help — Functional Details: Manage Billing Documents, Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html)

Không yêu cầu post một invoice sai trước rồi mới hủy chỉ để tạo được dòng đảo. Nếu thiết kế xử lý hủy trước post, kết quả không có FI là đúng của tình huống đó.

Ca R có B05/C05 chính là loại này: gross nguồn 3,3 triệu nhưng ảnh hưởng FI bằng 0.

### 15.2. Hủy sau khi đã post

Nếu invoice đã post, cancellation cần có kết quả đối ứng trong kế toán theo luồng được hỗ trợ. Trong quy trình chuẩn ứng dụng được nêu, cancellation của billing đã post được hệ thống post để bù chứng từ gốc. Vẫn phải xác minh journal entry và lỗi nếu có.

Cần kiểm tra:

- Cancellation có tham chiếu đúng invoice gốc không?
- Bút toán đối ứng có được post chưa?
- Ngày, tiền tệ, amount và các chiều hạch toán có đúng không?
- Có payment/clearing hoặc chứng từ sau cần xử lý không?
- Nguồn có được mở lại cho billing đúng theo quy trình không?
- Output và thông tin tới khách được xử lý theo nghĩa vụ nghiệp vụ nào?

Không đánh dấu “đã hủy kế toán” chỉ từ số cancellation nếu chưa kiểm tra bước post của nó trong phạm vi đang áp dụng.

### 15.3. Ca C1: hủy B-A trước lần post đầu tiên

Ca C1 bắt đầu từ B-A đã lưu, gross 12.760.000 VND nhưng chưa từng post. Nghiệp vụ xác định invoice sai và quyết định hủy thay vì sửa/release.

Sau khi hủy đúng luồng theo dữ kiện:

~~~text
Billing gốc: có
Cancellation billing: có
Journal entry từ cặp này: không có
AR ròng từ cặp này: 0
Doanh thu/thuế FI từ cặp này: 0
~~~

Không lấy hai total hiển thị rồi cộng thành 25.520.000 VND giá trị nghiệp vụ. Cặp gốc/hủy là lịch sử của một đối tượng đã được triệt tiêu theo luồng, không phải hai invoice thương mại active.

### 15.4. Ca C2: đã post, hủy rồi tạo lại có giá trị đúng

Ca C2 độc lập, bắt đầu sau khi B-A đã post. Sau kiểm tra, nghiệp vụ phê duyệt cancellation đầy đủ và tạo invoice mới B-A-NEW với net 11.500.000, tax 1.150.000, gross 12.650.000 VND. Mọi bước được phép và thành công, không có payment/clearing.

~~~text
Gross FI ròng
= 12.760.000 gốc
− 12.760.000 cancellation
+ 12.650.000 invoice mới
= 12.650.000 VND

Net FI ròng
= 11.600.000 − 11.600.000 + 11.500.000
= 11.500.000 VND

Tax FI ròng = 1.150.000 VND
~~~

Giữ tham chiếu gốc–hủy–mới và kiểm tra source item không còn bị billing ngoài lượng/giá trị được phép. Không cộng gross gốc với invoice mới rồi bỏ cancellation.

### 15.5. Hủy billing không tự đảo PGI

Trong ca A, PGI trước đó có giá vốn 7.000.000 VND. Hủy invoice không tự chứng minh hàng đã về kho hoặc chứng từ PGI đã đảo.

Nếu mục tiêu chỉ sửa invoice và hàng vẫn đã giao đúng, PGI có thể tiếp tục giữ hiệu lực theo quyết định nghiệp vụ. Nếu giao sai hoặc khách trả hàng, cần xử lý logistics/returns/reversal phù hợp. Đừng dùng cancellation billing như bằng chứng tồn kho đã tăng lại.

### 15.6. Hủy có payment hoặc clearing cần thêm kiểm tra

Nếu invoice đã được thanh toán hoặc đã clear với chứng từ khác, cancellation có thể cần phối hợp FI-AR và xử lý các phụ thuộc theo thiết kế. Không sao chép ca C2 không có payment vào tình huống đã clear mà bỏ qua trạng thái customer account.

Chủ hồ sơ cần xác định mục tiêu là sửa invoice, hoàn tiền, giữ tiền trả trước hay xử lý tranh chấp. Các kết quả đó không được quyết định chỉ bằng nút Cancel.

## 16. Mẫu xử lý lỗi và bàn giao

### 16.1. Hồ sơ tối thiểu

~~~text
Billing document và loại:
Nguồn order/delivery/request và item:
Company code, customer/payer:
Billing date và posting date hiệu lực:
Document currency, net/tax/gross:
Tính liên quan accounting và kiến trúc:
Lifecycle status, posting status, posting block:
Thời điểm và cách tạo/release:
Message đầy đủ, log/job/message ID nếu có:
Journal entry liên quan hoặc kết quả tra cứu:
Cancellation/payment/clearing liên quan:
Nguyên nhân đã xác minh:
Thay đổi được phê duyệt và nơi thực hiện:
Kết quả release lại cùng chứng từ:
Đối chiếu giá trị/tài khoản/assignment:
Output và bước tiếp theo:
Người phụ trách và bằng chứng cuối:
~~~

Không kết luận “không có journal entry” nếu chỉ chưa có quyền xem hoặc chỉ tìm bằng số billing trong trường sai. Ghi rõ phạm vi tra cứu và điều đã xác minh.

### 16.2. Mẫu kết luận ca A

~~~text
B-A đã tạo lúc 10:00, gross 12.760.000 VND.
Ban đầu chưa post do posting block; sau duyệt, release lỗi mapping freight account.
Mapping đúng được duy trì theo phê duyệt, release lại B-A thành công lúc 10:30.
Journal entry JE-A tại C100 được đối chiếu với B-A:
customer 12.760.000; net 11.600.000; tax 1.160.000 VND.
Các tài khoản và chiều hạch toán đạt theo thiết kế ca.
Chưa cancellation; customer item còn mở vì chưa payment/clearing.
Output email đang lỗi và có người xử lý riêng.
~~~

JE-A là nhãn đào tạo. Trong hồ sơ hệ thống, thay bằng khóa chứng từ thật và các bằng chứng có thể truy xuất.

### 16.3. Phân định trách nhiệm

| Vai trò | Việc chính |
| --- | --- |
| Billing owner | Kiểm tra invoice, block, phê duyệt và mục tiêu sửa/hủy |
| SD functional | Dữ liệu billing, pricing, document flow và release |
| Chủ dữ liệu BP | Customer/payer và dữ liệu company code liên quan |
| FI/AR | Tài khoản customer, kỳ, journal entry, công nợ và clearing |
| FI/CO hoặc accounting configuration | Account determination, assignment và các điều kiện hạch toán |
| Thuế/pricing | Tax code, condition và ảnh hưởng giá trị |
| Tích hợp/developer | Lỗi interface/enhancement và bằng chứng đích |
| Output owner | Kênh phát hành, người nhận và xử lý gửi lại |

Một lỗi có thể cần nhiều nhóm, nhưng bước tiếp theo phải có chủ cụ thể. “Đã gửi sang FI” chưa đủ đóng nhiệm vụ của SD nếu chưa có bằng chứng hoặc bàn giao được chấp nhận.

## 17. Ma trận kiểm thử chức năng đề xuất

Bộ ca dưới đây là thiết kế kiểm thử, chưa phải kết quả thực thi trên SAP. Tiền điều kiện phải được thiết lập trên môi trường phù hợp; không dùng thao tác thử ở production để tạo bằng chứng đào tạo.

| Mã | Điều kiện và hành động | Kết quả cần chứng minh |
| --- | --- | --- |
| T01 | Invoice có liên quan FI, tự động post và mọi dữ liệu hợp lệ | Billing được lưu, journal entry tạo đúng và truy ngược được |
| T02 | Lưu invoice với posting block có chủ đích | Có billing, chưa có journal entry, chủ duyệt và lý do rõ |
| T03 | Gỡ block đúng quyền nhưng còn lỗi mapping | Chưa post, log đúng nguyên nhân; không tạo invoice mới |
| T04 | Ca A sửa mapping hợp lệ rồi release lại B-A | B-A post thành công; customer 12,76 triệu và các dòng đúng |
| T05 | Customer company code data chưa đủ | Lỗi được phân loại đúng, sửa dữ liệu rồi xử lý lại |
| T06 | Tax code không đáp ứng tài khoản | Billing vẫn có; post bị từ chối và có bằng chứng tax/account |
| T07 | Pricing incomplete | Không coi tổng net đang thấy là đủ; kiểm tra status và điều kiện |
| T08 | Tài khoản xác định được nhưng không phù hợp FI | Phân biệt tìm account với điều kiện post account |
| T09 | Kỳ posting date không cho phép | Ghi message, phối hợp quyết định kỳ, không tự đổi ngày vượt lỗi |
| T10 | Thiếu quyền release | Không diễn giải thành thiếu account mapping |
| T11 | Pro forma PF không liên quan FI | Không có AR/journal entry từ PF theo thiết kế, không báo tồn đọng lỗi |
| T12 | FI thành công nhưng output email lỗi | FI vẫn đạt, theo dõi gửi lại output riêng |
| T13 | Invoice đã clear | Tìm được trong all/cleared items, không báo chưa post |
| T14 | Job có tám thành công và hai chưa post | Báo kết quả từng chứng từ, không chỉ trạng thái job |
| T15 | Timeout sau release | Tra status và journal entry trước retry; không tạo nghĩa vụ trùng |
| T16 | Ca R nhiều trạng thái | Active gross 30,8; đã post ròng 17,6; AR mở 16,5 triệu |
| T17 | Ca D1 và D2 với hai quy tắc ngày | Posting date/kỳ theo dữ kiện, không suy từ ngày release |
| T18 | Hủy trước từng post | Có gốc/hủy, không tạo FI cho cặp theo ca |
| T19 | Hủy sau post rồi tạo lại C2 | Đối chiếu gốc/hủy/mới, gross ròng 12,65 triệu |
| T20 | External finance hoặc FI-CA được chọn trong ca riêng | Có đường bằng chứng đúng kiến trúc, không ép local AR kiểu ca chính |

Mỗi ca cần ghi tập dữ liệu, cách tạo/release, trạng thái trước/sau, message và khóa chứng từ. Nếu kết quả số tiền đúng nhưng tài khoản hoặc customer sai, ca chưa đạt. Nếu đúng status nhưng không truy ngược được nguồn, cần xác định giới hạn bằng chứng trước khi nghiệm thu.

### 17.1. Các chiều kiểm tra không được bỏ

- **Đúng chứng từ:** journal entry tham chiếu đúng billing.
- **Đúng hiệu lực:** đã post, chưa bị triệt tiêu ngoài phạm vi hoặc có giải thích gốc/hủy.
- **Đúng số tiền:** document currency và các currency type không bị trộn.
- **Đúng phân loại:** customer, tài khoản, account assignment và kỳ phù hợp.
- **Đúng tập đối chiếu:** active, canceled, pro forma, posted và pending được tách rõ.
- **Đúng bước sau:** output và clearing có bằng chứng riêng.

### 17.2. Kiểm thử lại sau sửa nguyên nhân

Chỉ mở rộng kiểm thử khi thay đổi tác động phạm vi dùng chung hoặc xuất hiện rủi ro cụ thể. Ví dụ một record account determination mới dùng cho nhiều nhóm vật tư cần ca hồi quy phù hợp; sửa địa chỉ output của một invoice không đòi chạy lại toàn bộ luồng định giá tồn.

Dù phạm vi nhỏ, phải đọc lại chính chứng từ bị lỗi để xác nhận nó đã được xử lý. Một invoice mẫu khác post thành công không chứng minh B04 đã hết tồn đọng.

## 18. Bài tập tự luyện

Làm phần đề trước khi xem đáp án. Các ca A, R, D, FX, DR và C là độc lập theo chỉ dẫn; không cộng số liệu giữa chúng.

1. Có số billing document và PDF preview đã đủ để khẳng định kế toán đã post chưa? Nêu hai bằng chứng cần bổ sung trong ca FI-AR cùng hệ thống.

2. Phân biệt một invoice chờ posting block có chủ đích với invoice từng release nhưng lỗi account determination. Chúng cần hành động tiếp theo khác nhau thế nào?

3. Vì sao lifecycle status Completed không được dùng như bằng chứng chung rằng mọi billing đều có local journal entry?

4. Ca A: tính giá hàng, giảm giá 5%, net gồm freight, tax 10% và gross từ các dữ kiện 100 EA × 120.000 VND và freight 200.000 VND.

5. Ca A có tổng Nợ/Có minh họa 13.360.000 VND nhưng gross 12.760.000 VND. Hãy giải thích vì sao hai số khác nhau mà chứng từ vẫn cân đối.

6. Tại 10:12 ca A, billing đã lưu và release lỗi vì thiếu mapping freight account. Có nên tạo B-A2 hoặc post FI thủ công cùng amount để giải quyết không? Nêu cách xử lý theo dữ kiện.

7. Sau sửa và release lại, nêu các giá trị cần kiểm tra ở customer, doanh thu/giảm trừ/freight và tax. Vì sao chỉ kiểm tra status chưa đủ?

8. Ca A đã post đúng nhưng email output lỗi. Kết luận FI và hành động tiếp theo là gì? Có cần hủy invoice chỉ vì email lỗi không theo dữ kiện ca?

9. Ca A có PGI giá vốn 7.000.000 VND từ trước. Vì sao không dùng chứng từ đó làm bằng chứng B-A đã tạo AR 12.760.000 VND?

10. Ca R có tám billing gốc với net 10, 5, 8, 4, 3, 6, 2, 1 triệu VND. Tính tổng net, tax và gross đã lưu theo thuế minh họa 10%.

11. Ca R: xác định tập invoice thương mại active có liên quan post; tính gross active, gross đã post và gross chưa post.

12. Ca R: vì sao B05/C05 không tạo FI nhưng B07/C07 phải xuất hiện trong lịch sử FI? Tính gross FI ròng.

13. Ca R: tính customer AR còn mở sau khi B08 1,1 triệu đã clear, B01/B02 vẫn mở và không có nghiệp vụ khác.

14. Ca R: tính tỷ lệ post theo số active invoice và theo gross active. Vì sao hai tỷ lệ không bằng nhau?

15. Người dùng không thấy invoice P trong danh sách open items. Điều này có chứng minh chưa post không? Nêu các bộ lọc/tham chiếu cần kiểm tra.

16. Ca D1 lưu billing date 30/11 và release 02/12, dùng ngày billing làm posting date theo dữ kiện. Nghiệp vụ thuộc kỳ nào của năm tài chính dương lịch? Ngày release nói điều gì khác?

17. Ca FX gross 1.100 USD. Tính gross VND ở hai rate 25.000 và 25.200. Chênh 220.000 có tự là khoản lãi/lỗ tỷ giá đã post không?

18. Ca C2 có invoice gốc gross 12.760.000, cancellation đủ cùng giá trị và invoice mới gross 12.650.000 VND. Tính gross FI ròng và giải thích vì sao không cộng hai invoice dương rồi bỏ cancellation.

19. Một job release chọn mười invoice, tám thành công, một block, một tax error. Job kết thúc bình thường. Hãy viết kết luận đúng và dữ liệu phải giữ để chạy lại.

20. Ca DR post net vào tài khoản nghĩa vụ hợp đồng theo thiết kế đã cho. Có thể kết luận invoice post thành công nhưng chưa ghi net vào doanh thu không? Cần kiểm tra thêm quy trình nào để kết luận về revenue recognition?

## 19. Đáp án và cách tự đối chiếu

1. Chưa đủ. Cần posting status phù hợp và journal entry đã post có tham chiếu đúng billing, sau đó đối chiếu dữ liệu. Preview không thay bằng chứng kế toán hoặc trạng thái gửi cuối.

2. Block chờ duyệt cần chủ kiểm soát hoàn tất và cho phép release. Lỗi account determination cần phân tích dữ liệu/record/cấu hình rồi sửa nguyên nhân và release lại. Không tự phân loại mọi chưa post là lỗi kỹ thuật.

3. Completed có ngoại lệ như pro forma không liên quan FI hoặc luồng invoice list/IDoc được tài liệu ứng dụng nêu. Cần loại billing, kiến trúc, posting status và đường bằng chứng đúng của ca.

4. Giá hàng 12.000.000; giảm 600.000; net 11.600.000; tax 1.160.000; gross 12.760.000 VND. Freight 200.000 nằm trong base net tính thuế theo giả định.

5. Bên Nợ có customer gross 12.760.000 và giảm trừ 600.000, tổng 13.360.000. Bên Có có doanh thu hàng 12.000.000, freight 200.000, tax 1.160.000, cũng 13.360.000. Gross chỉ là dòng customer, không phải tổng mọi Nợ.

6. Theo ca, không dùng invoice mới hoặc bút toán tay làm cách thay thế release. Giữ B-A, log và dữ liệu access; chủ cấu hình sửa mapping đúng đã phê duyệt rồi release lại B-A và đối chiếu kết quả để tránh trùng nghĩa vụ.

7. Customer Nợ 12.760.000; giảm trừ Nợ 600.000; doanh thu hàng Có 12.000.000; freight Có 200.000; tax Có 1.160.000 VND theo thiết kế. Kiểm tra thêm nguồn, ngày, tiền tệ và assignment; status thành công chưa chứng minh các trường này đúng.

8. FI đã post và được xác minh. Xử lý lỗi địa chỉ/kênh output theo chức năng và quyền, kiểm tra gửi lại. Dữ kiện không yêu cầu hủy invoice hoặc tạo invoice mới chỉ vì email lỗi.

9. PGI phản ánh xuất tồn/giá vốn, có nguồn và tài khoản khác. AR của invoice phải được chứng minh bằng journal entry tham chiếu B-A và dòng customer gross; số 7.000.000 không phải gross invoice.

10. Net 39 triệu, tax 3,9 triệu, gross 42,9 triệu VND. Đây là tổng tám billing gốc, chưa phân loại hiệu lực hoặc FI.

11. Tập active là B01/B02/B03/B04/B08, gross 30,8 triệu. Đã post B01/B02/B08 gross 17,6 triệu; chưa post B03/B04 gross 13,2 triệu, trong đó chờ duyệt 8,8 và lỗi 4,4 triệu.

12. B05 chưa từng post nên cặp hủy không có ảnh hưởng FI theo ca. B07 đã post rồi C07 post đối ứng nên phải giữ lịch sử và tính ròng. Gross FI gốc 19,8 trừ C07 2,2 bằng 17,6 triệu VND.

13. AR mở 17,6 − 1,1 = 16,5 triệu VND; khớp B01 11 cộng B02 5,5. Không dùng net 16 triệu làm gross phải thu.

14. Theo số: 3/5 = 60%. Theo gross: 17,6/30,8 ≈ 57,14%. Các invoice có giá trị khác nhau nên tỷ lệ theo số và theo tiền đo hai đại lượng khác.

15. Không. Invoice có thể đã clear hoặc bị lọc sai. Kiểm tra all/cleared items, company code, customer, ngày/key date, billing reference, journal entry và clearing liên quan.

16. Posting date là 30/11 theo dữ kiện nên thuộc kỳ 11. Release 02/12 cho biết thời điểm xử lý yêu cầu, không tự đổi kỳ ghi sổ.

17. Hai gross quy đổi là 27.500.000 và 27.720.000 VND. 220.000 là chênh hai phương án thay thế, chưa tự là một journal entry tỷ giá. Phải đọc chứng từ thực, rate và nghiệp vụ tiếp theo.

18. Gross FI ròng 12.760.000 − 12.760.000 + 12.650.000 = 12.650.000 VND. Bỏ cancellation sẽ làm cao giá trị; giữ chuỗi gốc/hủy/mới và nguồn tương ứng.

19. Tám invoice post thành công, hai chưa post: một chờ block và một tax error. Giữ billing ID, status, log/message, accounting keys của tám thành công và lý do/hành động cho hai còn lại. Chạy lại đúng tập sau khi điều kiện được giải quyết, không tạo invoice lại.

20. Có, theo dữ kiện DR. Cần bằng chứng journal entry đúng tài khoản nghĩa vụ và quy trình/sự kiện revenue recognition riêng để xác định khi nào, bao nhiêu được chuyển thành doanh thu. Post invoice và nhận diện doanh thu là hai câu hỏi trong kiến trúc đó.

## 20. Tài liệu tham khảo

Các nguồn sau là tài liệu SAP theo sản phẩm và release của trang. Khi áp dụng, chọn đúng app, loại accounting và cơ chế tích hợp của môi trường. Các ngoại lệ không được dùng để bỏ qua bằng chứng post; chúng giúp chọn đúng bằng chứng.

1. [SAP Learning — Executing the Billing Process and the Integration to SAP S/4HANA Finance](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-billing-process-and-the-integration-to-sap-s-4hana-finance_e2dd5db3-73c3-4cda-8ad5-1e7f39f04fba).
2. [SAP Help — Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/7269b753128eb44ce10000000a174cb4.html).
3. [SAP Help — Posting Billing Documents to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).
4. [SAP Help — Schedule Billing Release](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/f76ac64159514ed698e5f2921c7b19d5.html).
5. [SAP Help — Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d2185b549a8c8e4ce10000000a4450e5.html).
6. [SAP Help — Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html).
7. [SAP Learning — Setting Up Account Determination](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b).
8. [SAP Help — Billing Documents Blocked for Accounting](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/ab70b6535fe6b74ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2602.500).
9. [SAP Help — Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html?locale=en-US).
10. [SAP Help — Display Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4e69fcc869d94c348b4577291c7c1a09.html?local=20en-US&locale=en-US).
11. [SAP Help — Clearing Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/a21af993466648b994144cdd15ab1a39.html).
12. [SAP Help — Change Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/117e8357cb015c08e10000000a441470.html).
13. [SAP Help — Post to Accounting, Billing Document API](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/d174f0e5b5ce4302a538fb724a7d3aa8.html?q=NEO01).
14. [SAP Help — Functional Details: Manage Billing Documents, Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html).
15. [SAP Help — Important Information for Changing Specific Fields](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/3f317b1c6490448db7715850424a49f6.html).
