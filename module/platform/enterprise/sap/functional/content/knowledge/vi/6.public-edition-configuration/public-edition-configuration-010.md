# So sánh cách đáp ứng cùng yêu cầu bằng CBC và IMG trên hai môi trường hỗ trợ tương ứng

Cùng một yêu cầu nghiệp vụ có thể được đáp ứng bằng quy tắc tương đương trên SAP S/4HANA Cloud Public Edition và SAP S/4HANA on-premise hoặc Private Edition, nhưng điểm truy cập, phạm vi cấu hình, quyền và vòng đời chuyển thay đổi có thể khác nhau. So sánh có giá trị phải bắt đầu từ hành vi cần đạt, rồi ánh xạ sang cơ chế được hỗ trợ của từng môi trường.

Không nên so sánh bằng cách mở một màn hình giống nhau và kết luận hai nền tảng tương đương. Cũng không thể suy rằng một lựa chọn xuất hiện trong IMG thì nhất định có activity tương ứng trong Public Edition. Người SAP Functional cần chứng minh ba điều: yêu cầu có được hỗ trợ không, tham số nào tạo ra hành vi mong muốn và bằng chứng nào xác nhận kết quả ở từng môi trường.

Bài học xây dựng một phép so sánh có kiểm soát bằng ví dụ kiểm tra chênh lệch giá hóa đơn mua hàng. Nội dung kết nối MM với FI và điều kiện dữ liệu liên quan, đồng thời chỉ ra cách áp dụng phương pháp cho CO, SD, PP và logistics. Các mã cùng số liệu là dữ kiện học tập; không mô tả thao tác đã được thực hiện trên một hệ SAP thực.

## 1. Xác định hai môi trường được phép so sánh

Trong bài, hai nhánh chính là:

- **Nhánh C:** SAP S/4HANA Cloud Public Edition, landscape ba hệ thống, sử dụng SAP Central Business Configuration và các configuration activity được hỗ trợ tại tenant cấu hình.
- **Nhánh I:** SAP S/4HANA on-premise hoặc Private Edition, sử dụng IMG và CTS theo thiết kế của landscape.

CBC là dịch vụ quản lý và điều phối cấu hình tập trung. Một activity mở từ CBC có thể chạy trong tenant S/4HANA đích. IMG là cấu trúc hướng dẫn các hoạt động Customizing của môi trường hỗ trợ nó. Vì vậy, “làm bằng CBC” và “làm bằng IMG” là cách gọi hai luồng làm việc; không có nghĩa mọi dữ liệu của nhánh C được lưu trong giao diện CBC hoặc IMG là toàn bộ nền tảng triển khai của nhánh I.

Public Edition còn có khác biệt giữa 2SL và 3SL, với các môi trường cấu hình tùy cài đặt. Nếu hệ thực tế là 2SL, phải sửa kế hoạch nhánh C theo workflow tương ứng, không giữ nguyên giả định Development–Test–Production của bài. Tham khảo [SAP Learning: Choosing the System Landscape Type](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/choosing-the-system-landscape-type_b60e440b-5e23-400e-9b73-0840ae21a977).

Không mở SPRO trong Public Edition như một cách thay thế chung cho các activity được cung cấp. Tương tự, có IMG không có nghĩa người dùng được sửa mọi đối tượng hoặc đổi cấu hình trực tiếp tại Production. Mỗi nhánh phải có đúng quyền và môi trường cấu hình được chỉ định.

| Hồ sơ môi trường | Nhánh C cần ghi | Nhánh I cần ghi |
|---|---|---|
| Sản phẩm và phiên bản | Public Edition, release và nội dung liên quan | S/4HANA on-premise/Private Edition, release và mức cập nhật |
| Landscape | 3SL trong giả định bài | Các hệ và client theo thiết kế thực tế |
| Điểm cấu hình | Workspace CBC và tenant nguồn | Hệ/client cấu hình, SAP Reference IMG hoặc Project IMG |
| Điểm kiểm thử | Test system/tenant | QAS hoặc hệ/client test được giao |
| Quyền | Quyền CBC và quyền activity tại S/4HANA | Quyền truy cập IMG/activity và quyền ghi thay đổi |
| Đường chuyển | Cơ chế Public Edition đúng loại nội dung | CTS và tuyến chuyển được quản lý |
| Dữ liệu | Dữ liệu chuẩn bị riêng tại nguồn/test khi cần | Dữ liệu chuẩn bị riêng tại nguồn/test khi cần |

Nếu dùng ECC thay nhánh I, phải ghi rõ đây là phép so sánh khác. Nhiều khái niệm Logistics Invoice Verification có liên hệ, nhưng không vì đường dẫn gần giống mà bỏ qua khác biệt dữ liệu, ứng dụng, kế toán và khả năng của release ECC đó.

## 2. So sánh hành vi, tham số và vòng đời

Một phép so sánh đầy đủ có ba lớp:

**Lớp nghiệp vụ:** Cùng điều kiện đầu vào phải tạo cùng kết quả mong muốn trong phạm vi yêu cầu. Ví dụ, hóa đơn có giá cao hơn ngưỡng phải bị chặn thanh toán theo thiết kế, nhưng vẫn có thể được hạch toán.

**Lớp cấu hình:** Xác định các khóa, cờ kiểm tra, giá trị và phụ thuộc thực sự điều khiển hành vi. Cùng số 5 trên hai màn hình chưa đủ nếu một bên là 5% còn bên kia là số tiền, hoặc một bên đã bật kiểm tra còn bên kia chưa bật.

**Lớp triển khai:** Xác định cách lưu, ghi nhận, chuyển và kiểm chứng tại đích. Save ở nguồn chưa chứng minh hệ test đã nhận cùng giá trị.

| Kết luận so sánh | Cần chứng minh |
|---|---|
| Hai bên có điểm cấu hình liên quan | Tài liệu đúng sản phẩm/release và activity thực tế |
| Hai bên có tham số tương đương | Ý nghĩa, đơn vị, khóa và trạng thái kích hoạt khớp |
| Hai bên đáp ứng cùng yêu cầu | Bộ ca có thể so sánh và kết quả nghiệp vụ đạt |
| Hai bên có cùng thao tác | Chỉ kết luận cho thao tác được quan sát; không cần giống để đạt yêu cầu |
| Hai bên có cùng toàn bộ khả năng | Không suy ra từ một ví dụ thành công |

Không dùng số lần bấm, tên bảng kỹ thuật hoặc hình thức giao diện làm tiêu chí chính. Chúng có thể giúp truy vết, nhưng không thay kết quả nghiệp vụ.

Một yêu cầu đáp ứng bằng cấu hình chuẩn ở cả hai nhánh là cơ sở tốt để học ánh xạ. Nếu nhánh I cần enhancement riêng còn nhánh C cần thiết kế mở rộng khác, phải trình bày thành các phương án có điều kiện, không gọi là “cùng một bước cấu hình”.

## 3. Định nghĩa yêu cầu chung trước khi mở công cụ

### 3.1. Yêu cầu học tập

Doanh nghiệp muốn kiểm soát chênh lệch giá tăng của hóa đơn nhà cung cấp có tham chiếu PO. Trong phạm vi ca thử, nếu chênh lệch giá **vượt 5%**, hóa đơn vẫn được hạch toán nhưng phải bị chặn thanh toán để xử lý riêng. Nếu không vượt 5%, không bị chặn vì quy tắc chênh lệch giá này.

Đây là yêu cầu **chặn thanh toán sau khi hạch toán**, không phải yêu cầu ngăn tạo chứng từ kế toán. Hai kết quả không thể thay thế nhau khi nghiệm thu.

SAP mô tả trong Logistics Invoice Verification: vượt giới hạn trên có thể cho phép post nhưng đặt payment block; việc release để thanh toán là bước riêng. Tham khảo [SAP Help: Invoice with Variances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/4270b6531de6b64ce10000000a174cb4.html?locale=en-US).

### 3.2. Phạm vi và loại trừ

Ca chính có một item PO tiêu chuẩn, giá PO không được đánh dấu estimated price; quantity hóa đơn bằng quantity đã nhận, cùng đơn vị tính và đơn vị giá. Không dùng subsequent debit/credit, service limit, intercompany đặc thù hoặc invoice không tham chiếu PO.

Bỏ qua thuế, ngoại tệ, phụ phí, chiết khấu và làm tròn có thể gây nhiễu. Các quy tắc chặn khác không được tạo kết quả chặn trong ca. Người test vẫn ghi nhận chúng nếu xuất hiện, thay vì tự xóa để làm kết quả giống dự kiến.

Giới hạn 5% là dữ kiện giả định được duyệt cho bài thực hành, không phải mặc định SAP hay mức khuyến nghị vận hành. Việc không kiểm tra giới hạn dưới và số tiền tuyệt đối trong ca là cách cô lập một quy tắc để học; không phải hướng dẫn bỏ kiểm soát của hệ thật.

### 3.3. Đơn vị tổ chức tương đương

Giả sử company code nhánh C là C100 và nhánh I là I100. Chúng được coi là vai trò tương đương trong bài, không phải cùng một đối tượng kỹ thuật. Company code của hai hệ không cần có cùng mã để so sánh, nhưng cần cùng ý nghĩa cho dữ liệu thử.

| Thuộc tính nghiệp vụ | Nhánh C | Nhánh I | Yêu cầu để so sánh |
|---|---|---|---|
| Company code thử | C100 | I100 | Đều áp dụng quy tắc của bài |
| Tiền tệ ca | VND | VND | Cùng cách hiểu giá trị |
| Loại PO/item | Loại được hỗ trợ trong scope | Loại tương đương | Cùng luồng invoice được kiểm tra |
| Product/material | Mã thử của nhánh C | Mã thử của nhánh I | Cùng quantity, đơn vị và price control giả định |
| Supplier | BP nhà cung cấp thử | BP nhà cung cấp thử | Không có payment block khác làm nhiễu |
| Ngày/kỳ | Ngày hợp lệ tại C | Ngày hợp lệ tại I | Đều cho phép hạch toán ca |

Không sao chép chứng từ từ hệ này sang hệ kia như thể chúng dùng chung số dư hoặc master data. Tạo dữ liệu tương đương bằng công cụ được hỗ trợ ở mỗi môi trường.

## 4. Ánh xạ điểm cấu hình của cùng quy tắc

Trong Public Edition, Set Tolerance Limits có configuration activity/SSCUI ID 101947. Trong tài liệu Public Edition, tolerance key PP liên quan price variance và tolerance được duy trì theo company code/tolerance key. Tham khảo [SAP Learning: Supplier Invoice Tolerance Configuration](https://learning.sap.com/courses/leveraging-artificial-intelligence-in-sourcing-and-procurement/using-business-ai-for-sourcing-and-procurement_da908832-d9bd-4965-925a-cf82215ee86d).

Ở nhánh dùng IMG, đường dẫn liên quan là Materials Management → Logistics Invoice Verification → Invoice Block → Set Tolerance Limits; transaction OMR6 được tài liệu đào tạo SAP nêu cho hoạt động này. Xem [SAP Learning: Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

| Khía cạnh | Nhánh C — CBC/Public Edition | Nhánh I — IMG |
|---|---|---|
| Điểm bắt đầu | Workspace và danh sách configuration activity | SPRO tới SAP Reference IMG hoặc Project IMG được dùng |
| Tìm chức năng | Tìm Set Tolerance Limits, xác nhận ID 101947 | Tới Logistics Invoice Verification → Invoice Block → Set Tolerance Limits |
| Đối tượng của ca | Company code C100, tolerance key PP | Company code I100, tolerance key PP |
| Kiểm tra trợ giúp | Configuration Help của activity/release | Tài liệu IMG activity và trợ giúp trường |
| Lưu giá trị | Save tại activity của tenant nguồn | Save tại activity của client nguồn |
| Giới hạn truy cập | Phạm vi activity được Public Edition cung cấp | Phạm vi IMG và quyền của hệ đang dùng |
| Bằng chứng | Giá trị/khóa đã đọc lại tại tenant | Giá trị/khóa đã đọc lại tại client |

Tài liệu cũ Public Edition có thể hướng dẫn Manage Your Solution. Đó là đầu mối để nhận diện activity, không phải lý do bỏ qua môi trường CBC thực tế của bài. Khi tài liệu và hệ khác điểm vào, kiểm tra release, landscape và help hiện hành.

Đặc biệt, đừng nhầm tolerance của bước tạo PO với tolerance của Logistics Invoice Verification. Cùng có chữ “price variance” nhưng điều kiện so sánh và thời điểm kiểm tra có thể khác. Mục tiêu của bài là giá invoice so với tham chiếu trong invoice verification.

## 5. Chuẩn hóa các tham số thành một bảng ý nghĩa

Trước khi nhập, viết bảng tham số chung. Bảng này là hợp đồng nghiệp vụ của bài, không phải yêu cầu rằng mọi màn hình có cùng bố cục.

| Tham số | Giá trị học tập tại C100 | Giá trị học tập tại I100 | Ý nghĩa |
|---|---|---|---|
| Tolerance key | PP | PP | Price variance của ca |
| Upper percentage | Check limit, 5% | Check limit, 5% | Kiểm tra mức tăng theo phần trăm |
| Upper absolute | Do not check | Do not check | Không tạo thêm ngưỡng số tiền trong ca cô lập |
| Lower percentage | Do not check | Do not check | Không đánh giá giá giảm trong phạm vi bài |
| Lower absolute | Do not check | Do not check | Không đánh giá giá giảm theo tiền trong bài |
| Các key/thiết lập khác | Giữ baseline đã xác nhận | Giữ baseline đã xác nhận | Không sửa hàng loạt để tạo kết quả |
| Estimated price | Không dùng trong PO thử | Không dùng trong PO thử | Tránh nhánh tolerance riêng |
| Yêu cầu xử lý | Post và payment block khi vượt | Post và payment block khi vượt | Không đổi thành hard error |

SAP giải thích có thể đặt các giới hạn trên/dưới và trạng thái Check limit/Do not check; giá trị 0 với kiểm tra được bật khác với không kiểm tra. Cần đọc logic đúng tolerance key, đặc biệt khi đồng thời dùng số tiền và tỷ lệ. Tham khảo [SAP Help: Setting Tolerances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/8770b6531de6b64ce10000000a174cb4.html).

Không chỉ so sánh con số hiển thị. Nếu một bên lưu 0 ở ô upper absolute nhưng chọn Do not check, còn bên kia chọn Check limit với 0, hai cấu hình không tương đương. Nếu một giới hạn bổ sung đang hoạt động, kết quả không còn chỉ phụ thuộc 5%.

Bảng cần lưu cả baseline trước thay đổi và giá trị đích của từng nhánh. Một bên có thể đã là 5%, bên kia là 3%; không gọi một trong hai là “SAP standard” nếu chưa có nguồn tham chiếu. Có thể cần thay một bên và giữ bên còn lại, nhưng phải có bằng chứng cho cả hai.

## 6. Thực hiện nhánh CBC trong môi trường hỗ trợ

### 6.1. Kiểm tra điều kiện trước thao tác

Xác nhận scope có luồng mua hàng/invoice cần cho bài, đúng workspace triển khai, đúng deployment target, đúng customizing tenant và quyền của người thực hiện. Quyền ở CBC không tự thay cho business role/catalog cần để mở và sửa activity tại S/4HANA.

Trong Product-Specific Configuration, activity được mở từ CBC có thể đưa người dùng sang bước cấu hình tại hệ đích. Cần Save trong activity; đổi Completed trong CBC không chứng minh giá trị đã được lưu. SAP nêu điều này tại [CBC User Guide: Performing Configuration Activities](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf#page=85).

### 6.2. Chuỗi thao tác của ca

1. Mở đúng workspace, tìm Set Tolerance Limits và xác nhận activity phù hợp release.
2. Mở Configuration Help, xác định khóa company code/tolerance key và ý nghĩa các giới hạn.
3. Kiểm tra tenant thực sự đang chạy activity.
4. Đọc baseline của C100/PP, ghi cả trạng thái kiểm tra và giá trị.
5. Thực hiện phần thay đổi đúng bảng tham số đã thống nhất.
6. Save, xử lý ghi nhận thay đổi theo cơ chế hệ thống.
7. Mở lại C100/PP và đọc đối chiếu.
8. Ghi ID nội dung/request, nếu có, cùng người thực hiện và thời điểm.
9. Cập nhật trạng thái công việc đúng mức bằng chứng.

Đừng đặt activity Completed trước rồi coi đó là bằng chứng thực hiện. Nếu Save lỗi, giữ trạng thái “chưa lưu thành công” dù người khác đã thay nhãn tiến độ.

### 6.3. Đưa nội dung tới Test

Trong 3SL, business configuration được quản lý qua Export Customizing Transports và nhập tại Test bằng Import Collection theo loại nội dung cùng phụ thuộc. Key-user extension có kênh khác; không dùng Export Software Collection làm vật chứa chung cho mọi cấu hình. Xem [SAP Learning: Processing Transports in Public Edition](https://learning.sap.com/courses/administrating-sap-s-4hana-cloud-public-edition/processing-transports-in-sap-s-4hana-cloud-public-edition_cb8abf97-aab1-4c3f-b5dc-b12bd8b2ad67).

Bài không yêu cầu thay đổi transport mode hoặc bỏ qua dependency. Ghi nhận cơ chế thực tế đang dùng, trạng thái export/import và đọc lại C100/PP tại Test trước khi chạy test nghiệp vụ.

Với hạng mục khác được xác nhận là current setting, có thể cần duy trì riêng tại các hệ liên quan. Không suy mọi activity mở từ CBC đều đi chung một gói hoặc mọi thiết lập ở Test đều được phép sửa. Phân loại theo đúng đối tượng, không theo hình thức giao diện.

## 7. Thực hiện nhánh IMG trong môi trường hỗ trợ

Ở hệ cấu hình của nhánh I, xác nhận đúng client, release, quyền thay đổi và tuyến CTS. Mở SPRO tới IMG được dự án dùng, rồi tới hoạt động Set Tolerance Limits trong Logistics Invoice Verification.

Chuỗi thao tác tương ứng:

1. Mở IMG activity phù hợp và đọc tài liệu.
2. Chọn đúng I100 và tolerance key PP.
3. Ghi baseline, gồm cờ kiểm tra, tỷ lệ và số tiền.
4. Nhập giá trị đích theo bảng ý nghĩa, không sao chép mù bố cục màn hình nhánh C.
5. Save và gán vào request/task theo cơ chế ghi nhận.
6. Đọc lại I100/PP tại nguồn.
7. Kiểm tra nội dung được ghi nhận có đúng đối tượng/khóa, không có thay đổi ngoài phạm vi.
8. Bàn giao request với đích, thứ tự, phụ thuộc và điều kiện dữ liệu.
9. Sau import, đọc lại I100/PP tại client test được chỉ định.

Trong CTS cổ điển, task và request cha có các bước release riêng; hoàn tất task chưa đồng nghĩa đã import tại hệ đích. Loại request theo cơ chế đối tượng, không chỉ theo việc người sửa là Functional. Tham khảo [SAP Learning: Customizing Procedure](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/customizing-procedure-1).

Không đổi route, client change options hoặc tham số hệ thống chỉ để hoàn thành ca so sánh. Nếu activity không cho thay đổi, kiểm tra đúng client và quyền với chủ nền tảng. Việc có quyền truy cập một transaction không chứng minh được phép import Production.

Cả hai nhánh đều cần trạng thái rõ: đã lưu nguồn, đã ghi nhận, đã chuyển tới test, đã đọc lại và đã kiểm thử. Khác công cụ không làm giảm yêu cầu bằng chứng.

## 8. Chuẩn bị dữ liệu tương đương để kết quả có thể so sánh

Tham số cấu hình khớp chưa đủ nếu hai nhánh dùng dữ liệu khác bản chất. Giá PO, estimated price, quantity đã nhận, invoice trước đó, đơn vị giá, price control hoặc payment block của supplier có thể làm phép so sánh mất ý nghĩa.

Bài dùng bộ dữ kiện cho mỗi ca độc lập:

| Dữ kiện | Giá trị giả định ở cả hai nhánh |
|---|---|
| Số item | Một item tiêu chuẩn, không dùng dịch vụ hoặc limit |
| Số lượng PO | 10 đơn vị |
| Giá PO | 100.000 VND/đơn vị |
| Giá trị tham chiếu | 1.000.000 VND |
| Goods receipt | Nhận đủ 10 đơn vị, giá trị 1.000.000 VND |
| Invoice đã có trước | Không có đối với PO/item của ca |
| Số lượng invoice thử | 10 đơn vị |
| Estimated price | Không chọn |
| Order unit và price unit | Cùng đơn vị, hệ số quy đổi 1:1 |
| Định giá material | Standard price 100.000 VND/đơn vị cho ca kế toán |
| Ngoại tệ, thuế, phụ phí | Không đưa vào bài tính |
| Điều kiện thanh toán | Không tạo payment block khác trong ca |
| Quyền và kỳ | Cho phép tạo/hạch toán chứng từ thử phù hợp |

Mỗi ca dùng PO/GR và invoice tham chiếu riêng, hoặc một trạng thái được khôi phục có kiểm soát trước ca. Không nhập lần lượt bốn invoice cho cùng 10 đơn vị rồi gọi là bốn ca giá độc lập; khi đó lịch sử invoice và lượng còn mở đã thay đổi.

Cần chuẩn bị dữ liệu chủ riêng ở từng hệ: product/material, supplier, tài khoản và những phạm vi tổ chức cần thiết. Một transport tolerance không mang theo mọi dữ liệu dùng thử. Nếu dữ liệu chưa có, trạng thái là “chưa đủ điều kiện test”, không phải “CBC/IMG không đáp ứng”.

Trong Public Edition có các app xử lý supplier invoice theo chức năng được hỗ trợ. Chẳng hạn Create Supplier Invoice - Advanced có App ID MIRO; tên MIRO xuất hiện ở app không có nghĩa Public Edition cung cấp toàn bộ quyền truy cập transaction như một hệ on-premise. Xem [SAP Help: Create Supplier Invoice - Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html?version=LATEST).

Chọn app hoặc transaction phù hợp ở mỗi nhánh và ghi lại. Nếu hai ứng dụng có khả năng khác nhau đối với một thao tác, kiểm tra hỗ trợ trước; không coi khác bố cục nhập liệu là khác bản chất tolerance.

## 9. Bộ ca thử chung và phép tính dự kiến

Với dữ kiện một item của bài:

    Giá trị tham chiếu = quantity invoice × giá PO
                      = 10 × 100.000
                      = 1.000.000 VND

    Chênh lệch tăng = giá trị invoice item − 1.000.000

    Tỷ lệ tăng = chênh lệch tăng / 1.000.000 × 100%

Công thức này phục vụ ca đã cô lập các yếu tố khác. Không áp nguyên cho subsequent debit, giá ước tính, phụ phí, đơn vị giá khác hoặc luồng đặc thù có cơ sở so sánh khác.

| Ca | Đơn giá invoice | Giá trị invoice | Chênh lệch | Tỷ lệ | Kết quả kỳ vọng của riêng PP |
|---|---:|---:|---:|---:|---|
| T0 | 100.000 | 1.000.000 | 0 | 0% | Không payment block do PP |
| T1 | 104.000 | 1.040.000 | 40.000 | 4% | Không payment block do PP |
| T2 | 105.000 | 1.050.000 | 50.000 | 5% | Không vượt giới hạn 5% của ca |
| T3 | 106.000 | 1.060.000 | 60.000 | 6% | Post được, payment block do price variance |

T2 là ca kiểm tra biên, cần quan sát giá trị được hệ thống tính và lưu. Nếu cơ sở số tiền hoặc độ chính xác thực tế khác giả định, phải điều chỉnh dữ liệu thử trước khi dùng kết quả để đánh giá biên. Bài chọn số tròn để giảm nhiễu làm tròn.

Kết quả của T0–T2 chỉ kết luận “không bị chặn do PP”. Một payment block từ điều khoản thanh toán, thao tác thủ công hoặc quy tắc khác vẫn có thể tồn tại; phải xác định nguyên nhân thực tế thay vì quy tất cả cho PP.

SAP mô tả cơ chế invoice variance và payment block trong tài liệu cho Private Edition: tolerance được cấu hình theo company code, và việc vượt tolerance có thể dẫn đến chặn thanh toán khi hạch toán. Tham khảo [SAP Learning: Posting Invoices with Variances](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/posting-invoices-with-variances).

### Trình tự quan sát mỗi ca

1. Ghi đúng mã ca, nhánh, company code và PO/item riêng.
2. Xác nhận GR và lịch sử invoice trước khi nhập.
3. Nhập giá trị invoice của ca, ghi thông báo xuất hiện.
4. Phân biệt kiểm tra/simulate, park và post; không lấy parked invoice làm bằng chứng đã hạch toán.
5. Nếu post thành công, ghi chứng từ invoice và chứng từ FI liên quan.
6. Đọc payment block cùng lý do/trạng thái liên quan.
7. Đối chiếu số tiền, tài khoản và PO history.
8. Ghi kết quả thực tế, điểm chưa xác định và bằng chứng.

Không bấm release payment block trước khi đã ghi nhận kết quả T3. Release là một bước nghiệp vụ khác, chỉ làm theo quy trình và quyền của ca thử. Bài không yêu cầu tạo thanh toán thực tế để chứng minh hóa đơn bị chặn.

## 10. Đối chiếu FI để tránh kết luận sai về tác dụng tolerance

Tolerance kiểm soát mức chấp nhận/chặn theo thiết kế; không làm chênh lệch invoice tự biến mất. Invoice trong ngưỡng 4% vẫn có khoản chênh lệch 40.000 VND cần được hạch toán theo quy tắc định giá và xác định tài khoản.

Với standard price của ca, SAP mô tả chênh lệch giá được ghi vào price difference account, trong khi standard price không đổi. Với moving average price, cách phân bổ có thể khác theo stock coverage. Vì vậy, không so sánh một bên standard price với bên kia moving average rồi kết luận CBC và IMG tạo kế toán khác nhau. Tham khảo [SAP Learning: Price Variance Posting Logic](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Đối với riêng T3, dưới giả định của bài:

| Bước | Nợ | Có | Giá trị |
|---|---|---|---:|
| Goods receipt | Tồn kho | GR/IR | 1.000.000 VND |
| Invoice receipt | GR/IR |  | 1.000.000 VND |
| Invoice receipt | Chênh lệch giá |  | 60.000 VND |
| Invoice receipt |  | Công nợ nhà cung cấp | 1.060.000 VND |

Tổng Nợ của invoice là 1.060.000 VND, bằng tổng Có. Công nợ đã tồn tại dù invoice bị chặn thanh toán; payment block không có nghĩa FI document chưa được tạo.

Tài khoản cụ thể của hai nhánh có thể khác mã. So sánh theo vai trò kinh tế và thiết kế chart of accounts đã ánh xạ, không yêu cầu cùng số G/L. Nếu nhánh I ghi vào tài khoản 6 chữ số còn nhánh C dùng mã khác, đó chưa phải khác biệt hành vi.

Đối với T1, khoản chênh lệch tương ứng là 40.000 VND; T2 là 50.000 VND. Không cộng các khoản này với T3 như một invoice chung. Mỗi ca có dữ liệu và chứng từ riêng.

Nếu tài khoản chênh lệch cần một đối tượng CO hoặc quy tắc gán bổ sung trong thiết kế thực tế, điều kiện đó phải sẵn sàng. Lỗi hạch toán do thiếu đối tượng chi phí không chứng minh tolerance đã biến thành hard stop. Cần phân loại lỗi theo nguyên nhân và kiểm tra lại sau khi dữ liệu/cấu hình liên quan được xử lý.

Bộ đối chiếu MM–FI tối thiểu của mỗi nhánh gồm:

- Quantity PO, GR và invoice của đúng item.
- Giá PO, giá invoice và khoản chênh lệch được tính.
- Tham chiếu giữa invoice MM với journal entry FI.
- GR/IR, công nợ, tài khoản chênh lệch và giá trị tồn theo giả định.
- Payment block cùng nguyên nhân.
- Company code, ngày hạch toán, tiền tệ và đối tượng báo cáo liên quan.

Không dùng một số tổng công nợ khớp để bỏ qua sai company code, sai tài khoản hoặc thiếu payment block. Mỗi kết quả phải gắn với tiêu chí của yêu cầu chung.

## 11. Lập bảng so sánh bằng chứng

Trước khi chạy thật, bảng dưới là kế hoạch; cột thực tế phải để “chưa thực hiện”. Không điền kết quả đạt chỉ từ tài liệu.

| Hạng mục | Nhánh C | Nhánh I | Tiêu chí so sánh |
|---|---|---|---|
| Nguồn cấu hình | Workspace/tenant cụ thể | Hệ/client cụ thể | Đúng ngữ cảnh được giao |
| Điểm cấu hình | Activity 101947 đã xác nhận | IMG activity/OMR6 đã xác nhận | Cùng quy tắc LIV price variance |
| Tham số | Readback C100/PP | Readback I100/PP | Cùng cờ và ngưỡng trong bảng ý nghĩa |
| Chuyển nội dung | Export/import và đích Test | Release/import và client test | Phiên bản đã kiểm tra tới đúng đích |
| Dữ liệu ca | PO/GR/item của nhánh C | PO/GR/item của nhánh I | Tương đương ngữ nghĩa và số lượng/giá |
| T0–T3 | Trạng thái thực tế + chứng từ | Trạng thái thực tế + chứng từ | Cùng kết quả kỳ vọng trong phạm vi |
| Kế toán | Vai trò tài khoản và số tiền | Vai trò tài khoản và số tiền | Khớp thiết kế đã ánh xạ |
| Ngoại lệ | Điểm khác/chưa rõ | Điểm khác/chưa rõ | Có phân tích, không che bằng kết luận chung |

Một kết luận đạt có giới hạn có thể viết:

“Trong hai môi trường và phiên bản được ghi nhận, cấu hình PP theo company code với upper percentage 5% và bộ giả định của ca cho kết quả tương đương: ca không vượt ngưỡng không bị chặn bởi PP; ca 6% được hạch toán và chặn thanh toán; đối chiếu MM–FI khớp. Điểm truy cập và quy trình chuyển nội dung khác nhau như hồ sơ.”

Câu trên chỉ được dùng sau khi thực sự có bằng chứng ở cả hai nhánh. Nó không kết luận mọi loại tolerance, mọi app hoặc mọi biến thể invoice đều giống nhau.

Nếu chỉ có quyền xem cấu hình, có thể lập bản ánh xạ và readback, nhưng phải ghi “chưa kiểm chứng bằng giao dịch”. Nếu chỉ có một môi trường, hoàn thành nhánh đang có và ghi nhánh còn lại là đối chiếu tài liệu/chưa thực hiện. Không dùng ảnh tài liệu đào tạo để giả làm bằng chứng test của dự án.

## 12. Khi kết quả khác nhau, tìm nguyên nhân theo lớp

Khác kết quả không tự chứng minh CBC có ít chức năng hơn IMG. Phải kiểm tra dữ liệu, giá trị thực tế tại đích và các quy tắc đang tác động.

| Hiện tượng | Kiểm tra theo thứ tự | Điều không nên kết luận vội |
|---|---|---|
| Cấu hình nguồn đúng, test không đúng | Đúng đích, đúng phiên bản, import, readback | Công cụ cấu hình không lưu được |
| T1 bị chặn ở một bên | Upper absolute, cờ kiểm tra, key khác, payment block khác | 5% được hiểu khác giữa hai nền tảng |
| T3 không post được một bên | Mã thông báo, dữ liệu, quyền, kỳ, tài khoản và tùy biến liên quan | Payment block đồng nghĩa hard error |
| T3 post nhưng không block | Đúng company code/key, cơ sở giá, dữ liệu PO, trạng thái thực tế | Tỷ lệ hiển thị 5% bảo đảm đã bật kiểm tra |
| Một bên dùng tolerance khác | Estimated price, loại invoice và luồng áp dụng | PP là key dùng cho mọi trường hợp |
| Kế toán vào tài khoản khác vai trò | Price control, xác định tài khoản, dữ liệu và phạm vi | Giao diện CBC thay đổi logic hạch toán |
| Chỉ một bên thấy activity | Edition/release, scope, localization, quyền, môi trường cấu hình | Activity IMG nào cũng có bản Public Edition |
| Hai bên khác mô tả/mã chứng từ | Ngôn ngữ, quy ước mã và đối tượng tương đương | Hành vi nghiệp vụ chắc chắn khác |

### 12.1. Cờ kiểm tra và ngưỡng bổ sung

Một bên có upper percentage 5% nhưng upper absolute Check limit = 0 không tương đương bên Do not check. Cần đọc cả radio button/cờ và giá trị, không chỉ chụp cột tỷ lệ.

Nếu dự án thực tế yêu cầu cả giới hạn tiền và tỷ lệ, phải kiểm tra logic kết hợp trong help của key và bổ sung ca chỉ vượt từng loại giới hạn. Bài cô lập phần trăm để phép so sánh ban đầu dễ đánh giá, không loại bỏ nhu cầu kiểm tra trường hợp kết hợp.

### 12.2. Giá ước tính và dữ liệu PO

PO được đánh dấu estimated price có thể dùng nhánh tolerance riêng như PS thay cho việc người test dự kiến ở PP. SAP lưu ý sự tồn tại của special tolerances cho estimated price trong [Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

Nếu một bên dùng estimated price còn bên kia không, trước hết làm cho dữ liệu tương đương hoặc tách thành một phép so sánh mới. Không chỉnh ngưỡng PP nhiều lần để ép một ca đang dùng điều kiện khác.

### 12.3. Chặn hạch toán và chặn thanh toán

Nếu yêu cầu thay đổi thành “không được post khi vượt 5%”, cần phân tích lại khả năng thông báo và kiểm soát được hỗ trợ của từng môi trường. Không hứa có thể đổi mọi thông báo thành Error hoặc làm hai nhánh giống nhau bằng một bước chung.

Ghi đúng message class/number, thao tác và cấu hình liên quan. Chỉ đánh giá phương án theo chức năng được hỗ trợ; không hướng dẫn sửa trực tiếp bảng hoặc bypass kiểm tra để đạt hình thức so sánh.

### 12.4. Các kiểu tolerance không có cùng tác dụng

PP price variance khác VP moving average price variance. SAP KBA mô tả VP kiểm tra thay đổi moving average price và còn có điều kiện/thông báo liên quan. Vì vậy, đổi PP sang VP chỉ vì đều chứa chữ “price” là sai đối tượng. Xem [SAP KBA 3052672: Tolerance key VP](https://userapps.support.sap.com/sap/support/knowledge/en/3052672).

Tương tự, quantity, small differences, limit item và subsequent debit/credit phải có ca riêng. Kết quả PP không bao phủ toàn bộ three-way matching hoặc mọi lý do invoice bị chặn.

## 13. So sánh giới hạn nền tảng một cách có căn cứ

Trong ca PP đã nêu, điểm tương đương nằm ở tham số và kết quả cần chứng minh. Khác biệt nằm ở điểm truy cập, quyền, phạm vi content và tổ chức chuyển. Không cần tuyên bố một công cụ “mạnh hơn” chỉ từ việc một bên có nhiều node hơn trên cây cấu hình.

Khi mở rộng sang yêu cầu khác, dùng bảng đánh giá:

| Câu hỏi | Nếu cả hai hỗ trợ | Nếu chỉ một bên hỗ trợ theo cách đang xét |
|---|---|---|
| Có cấu hình chuẩn cho hành vi không? | Ánh xạ tham số và test | Ghi khoảng trống, đánh giá phương án được hỗ trợ |
| Có cùng mức phạm vi tổ chức không? | Kiểm tra đúng khóa | Xem lại khả năng đáp ứng yêu cầu và phạm vi |
| Có cùng cơ chế tự động không? | Kiểm chứng điều kiện kích hoạt | Tách cấu hình với extension/tích hợp hoặc quy trình |
| Có cùng cách thay đổi nội dung không? | Lập vòng đời từng nhánh | Giữ cách triển khai riêng, không ép chung container |
| Có thể kiểm chứng trong môi trường hiện có không? | Chạy cùng hợp đồng test | Ghi giới hạn bằng chứng, không tạo kết quả giả |

Nếu nhánh I dùng code riêng để đáp ứng, phải ghi rõ “giải pháp có extension”, không so với nhánh C chỉ có cấu hình chuẩn mà giấu phần bổ sung. Nếu nhánh C có app hoặc scope mới không có trong release I, cũng phải nêu điều kiện release thay vì suy mọi bản S/4HANA giống nhau.

Với CO, SD, PP hoặc logistics, giữ phương pháp: cùng yêu cầu, cùng dữ liệu tương đương, đúng đối tượng cấu hình và bằng chứng đầu cuối. Không giả định có ánh xạ một-một giữa mọi CBC activity và IMG node.

Ví dụ, yêu cầu “một nhóm người dùng được phê duyệt” có thể liên quan workflow, responsibility và quyền; không chỉ một giá trị IMG. Yêu cầu “giá thành sản xuất đúng” cần nhiều điều kiện từ master data đến luồng lệnh và hạch toán. Cần phân rã trước khi chọn phép so sánh cụ thể.

## 14. Bài tập thực hành độc lập

### Đề bài

Hai môi trường được giao cùng yêu cầu của bài: với PO tiêu chuẩn không dùng estimated price, giá invoice tăng vượt 5% thì post được nhưng chặn thanh toán.

Nhánh C là Public Edition 3SL/CBC; nhánh I là Private Edition/IMG. Scope và quyền truy cập đã được xác nhận. Nhóm có dữ kiện:

- Cấu hình nguồn C100/PP: upper percentage Check limit 5%; upper absolute Do not check.
- Nhánh I, I100/PP: upper percentage Check limit 5%; upper absolute Check limit, giá trị 0.
- Nhóm chỉ ghi ảnh ở nguồn C, chưa có readback tại Test.
- Ca ở nhánh C dùng PO có estimated price được chọn.
- Ca ở nhánh I dùng PO không estimated price.
- Mỗi PO đặt và nhận đủ 10 đơn vị, giá 100.000 VND/đơn vị.
- Nhánh I thử invoice 1.040.000 VND và thấy payment block.
- Một thành viên kết luận “IMG chặt hơn CBC” và muốn giảm ngưỡng C còn 0% cho giống.
- Nhóm chưa đọc lý do block hoặc đối chiếu FI.

Hãy thực hiện trên giấy:

1. Chỉ ra những yếu tố làm hai nhánh chưa tương đương.
2. Tính tỷ lệ chênh lệch của invoice 1.040.000 VND.
3. Đề xuất thứ tự kiểm tra trước khi sửa thêm tham số.
4. Lập bảng dữ liệu và tham số chung cho phép thử lại.
5. Nêu bằng chứng cần có để kết luận đáp ứng yêu cầu.
6. Viết trạng thái bàn giao thay cho kết luận “IMG chặt hơn CBC”.

Bài phụ độc lập: ở cả hai môi trường, T3 có invoice 1.060.000 VND đã post, FI document cân bằng và payment block do price variance. Một người cho rằng yêu cầu thất bại vì “đã cho post”. Hãy đánh giá theo yêu cầu ban đầu và nêu việc cần làm nếu doanh nghiệp đổi sang yêu cầu hard stop.

### Gợi ý tự đối chiếu

Hai cấu hình upper absolute khác nhau, một bên có giới hạn 0 đang hoạt động. Dữ liệu estimated price cũng khác; nhánh C chưa được đọc lại Test. Kết quả chưa có cùng điều kiện và chưa được xác định nguyên nhân block.

Chênh lệch là 40.000 VND trên tham chiếu 1.000.000 VND, tương ứng 4%. Nó chưa vượt 5% trong ca cô lập phần trăm. Nhưng không thể dùng điều đó kết luận invoice không được block bởi bất kỳ quy tắc nào.

Trước hết xác nhận đúng đích, readback, trạng thái các giới hạn và lý do block; kiểm tra estimated price cùng key áp dụng, dữ liệu lịch sử và điều kiện khác. Không giảm ngưỡng C để ép kết quả. Nếu việc điều chỉnh upper absolute về đúng bảng được giao đã được phép trong lab, thực hiện đúng nguồn và vòng đời rồi đọc lại đích trước test.

Bảng chung cần cả cờ Check/Do not check, company code tương đương, PP, upper 5%, dữ liệu PO/GR không estimated price, đơn vị và giá giống giả định; các điều kiện khác được xác nhận. Dùng ca độc lập 0%, 4%, 5%, 6% với PO/item và invoice riêng.

Bằng chứng gồm activity/IMG mapping, baseline và giá trị sau, nội dung đã tới đích, dữ liệu đầu vào, thông báo, invoice MM, FI và payment block cùng lý do. Kết quả chỉ được ghi đạt sau khi thực hiện thực tế.

Trạng thái phù hợp: “Hai nhánh chưa có điều kiện tương đương; I có upper absolute 0 đang bật, C dùng PO estimated price và thiếu readback tại Test; block của I chưa xác định nguyên nhân; chưa đủ cơ sở kết luận khác biệt nền tảng.”

Ở bài phụ, post kèm payment block đúng yêu cầu ban đầu nếu các bằng chứng và giả định khác đều đạt. Hard stop là yêu cầu khác: phải đánh giá thông báo/cơ chế được hỗ trợ và tác động tới quy trình, lập tiêu chí chấp nhận cùng bộ test mới. Không đổi cách hiểu nghiệm thu sau khi đã thấy kết quả.

## 15. Mẫu kết luận và giới hạn của phép so sánh

Khi hoàn thành bài trên môi trường thật, báo cáo nên có bốn phần gắn với bằng chứng:

- **Yêu cầu chung:** hành vi cần đạt cùng điều kiện và loại trừ.
- **Cách đáp ứng từng nhánh:** activity CBC hoặc IMG, khóa, cờ/giá trị, quyền và vòng đời.
- **Kết quả kiểm chứng:** dữ liệu, ca, chứng từ, trạng thái và đối chiếu liên phân hệ.
- **Giới hạn:** release, scope, các trường hợp chưa thử và khác biệt chưa giải thích.

Không dùng thành công của một ca để kết luận hai edition tương đương toàn bộ. Không dùng thiếu quyền, thiếu dữ liệu hoặc import chưa xong làm bằng chứng nền tảng không hỗ trợ. Nếu chưa có hai môi trường, ghi đúng phần đã đọc và phần mới là thiết kế test.

Kỹ năng cần đạt là chuyển một yêu cầu nghiệp vụ thành hai cách triển khai được hỗ trợ và một bộ tiêu chí chung có thể kiểm chứng. Với cách đó, CBC và IMG được so sánh bằng kết quả quy trình, dữ liệu và bút toán, đồng thời vẫn giữ rõ các khác biệt về nền tảng và vận hành.
