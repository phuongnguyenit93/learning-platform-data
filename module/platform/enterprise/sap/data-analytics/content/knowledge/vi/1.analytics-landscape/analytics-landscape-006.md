# Đánh giá Business Data Cloud theo sản phẩm dữ liệu sẵn có

> Không chọn SAP Business Data Cloud chỉ vì danh mục giới thiệu có tên miền nghiệp vụ cần dùng. Cần chứng minh sản phẩm dữ liệu cụ thể có thể cấp cho đúng hệ thống nguồn, đủ ngữ nghĩa cho chỉ tiêu, đáp ứng yêu cầu lịch sử, độ mới và phân quyền của báo cáo sẽ bàn giao.
>
> Kết quả của bài đánh giá là một quyết định có điều kiện và bằng chứng kiểm chứng, không phải cam kết rằng mọi dữ liệu SAP đã có sẵn hoặc mọi dashboard đều dùng ngay được.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt sản phẩm dữ liệu, gói dữ liệu, gói thương mại và nội dung phân tích dựng sẵn trong một bài đánh giá BDC.
2. Lập ma trận từ yêu cầu báo cáo đến thực thể, khóa, độ hạt, tiền tệ, thời gian và nguồn chứng từ cần kiểm tra.
3. Kiểm tra tính sẵn có ở nhiều lớp thay vì đồng nhất việc thấy tên trong catalog với khả năng sử dụng thực tế.
4. Thiết kế thử nghiệm để đối chiếu số liệu, kiểm tra lịch sử và phân quyền của một ứng viên sản phẩm dữ liệu.
5. Đưa ra kết luận dùng nội dung chuẩn, mở rộng có kiểm soát, dùng kiến trúc kết hợp hoặc tạm chưa chọn BDC cho một phạm vi xác định.

Bài tập trung vào bước lựa chọn và kiểm chứng đầu vào phân tích. Không hướng dẫn thao tác mua gói dịch vụ, cấp quyền quản trị hay triển khai toàn bộ landscape.

## 1. Đánh giá từ đầu ra, không từ tên nền tảng

Một yêu cầu như “phân tích vốn lưu động bằng BDC” chưa đủ để chọn sản phẩm dữ liệu. Cần chuyển nó thành câu hỏi có thể đối chiếu với hệ thống nguồn, chẳng hạn:

- Tại cuối ngày 30/11, công ty còn bao nhiêu khoản phải thu chưa thanh toán?
- Chỉ tiêu được tính theo ngày hạch toán, ngày chứng từ hay ngày đến hạn?
- Có cần tái hiện số dư đúng như đã báo cáo cuối tháng trước, kể cả khi sau đó có thanh toán hoặc điều chỉnh?
- Báo cáo dùng tiền tệ giao dịch, tiền tệ công ty hay tiền tệ tập đoàn?
- Người quản lý công ty A có được xem chứng từ của công ty B không?
- Độ trễ chấp nhận được là 15 phút, một giờ hay một lần mỗi ngày?

Hai báo cáo cùng gọi là “công nợ” có thể cần các đầu vào khác nhau. Báo cáo danh sách khoản đang mở hiện tại không mặc nhiên trả lời được số dư tại ngày quá khứ. Báo cáo đã quy đổi sang tiền tệ tập đoàn không mặc nhiên đối chiếu trực tiếp được với tổng số tiền giao dịch.

Vì vậy, đơn vị đánh giá nhỏ nhất nên là **một nhu cầu đo lường gắn với sản phẩm dữ liệu và bằng chứng**, không phải toàn bộ BDC được chấm “có” hoặc “không”.

### Phiếu yêu cầu đầu ra tối thiểu

| Thuộc tính | Ví dụ yêu cầu cần ghi rõ |
|---|---|
| Đối tượng sử dụng | Chuyên viên công nợ, trưởng tài chính theo công ty |
| Quyết định hỗ trợ | Ưu tiên thu hồi nợ quá hạn theo khách hàng |
| Độ hạt đầu ra | Một dòng cho một khoản mục chứng từ tại một ngày chốt |
| Bộ lọc bắt buộc | Công ty, khách hàng, loại chứng từ, ngày chốt |
| Phép đo | Số tiền còn mở, số ngày quá hạn, nhóm tuổi nợ |
| Ngữ nghĩa thời gian | Ngày chốt theo lịch và múi giờ đã thống nhất |
| Yêu cầu lịch sử | Tái hiện 12 kỳ chốt tháng, không chỉ trạng thái mới nhất |
| Độ mới | Dữ liệu hoàn tất trước 08:00 mỗi ngày |
| Phân quyền | Chỉ công ty được cấp; có ca thử bị từ chối |
| Chuẩn đối chiếu | Báo cáo nguồn đã thống nhất cùng bộ lọc và thời điểm |

Các giá trị trên chỉ là ví dụ. Chúng phải được chủ báo cáo và chủ dữ liệu xác nhận trước thử nghiệm.

## 2. Hiểu các lớp sản phẩm trước khi kiểm tra tính sẵn có

### 2.1. Sản phẩm dữ liệu không chỉ là một bảng

Khi đánh giá một sản phẩm dữ liệu, cần đọc cấu trúc thực thể, quan hệ và ý nghĩa trường, không chỉ tìm một cột có tên gần giống yêu cầu. Phiếu đánh giá nên hỏi ai cung cấp, ai chịu trách nhiệm thay đổi và ai xử lý sự cố. Đây là các câu hỏi quản trị cần làm rõ bằng hồ sơ của đối tượng thực tế, không phải suy từ tên hiển thị.

Một ứng viên có thể cung cấp chứng từ giao dịch nhưng chưa phải mô hình chỉ tiêu cuối cùng. Nhóm dự án vẫn phải xác nhận cách kết hợp với dữ liệu chủ, tỷ giá hoặc lịch tài chính để tạo báo cáo mong muốn.

### 2.2. Không nhầm các lớp đóng gói

| Lớp cần phân biệt | Dùng để trả lời câu hỏi nào? | Bằng chứng cần lấy |
|---|---|---|
| Sản phẩm dữ liệu | Có dữ liệu nghiệp vụ gì, với ngữ nghĩa và phiên bản nào? | Định danh, thực thể, khóa, mô tả trường, nguồn |
| Data Package | Sản phẩm dữ liệu thuộc nhóm kỹ thuật nào? | Danh sách sản phẩm và phụ thuộc trong gói |
| Intelligent Package | Quyền sử dụng thương mại nào liên quan? | Xác nhận entitlement đúng hợp đồng và landscape |
| Intelligent content | Có mô hình hoặc nội dung phân tích dựng sẵn nào phục vụ người dùng? | Tài liệu nội dung, nguồn, bộ chỉ tiêu và giới hạn |
| Mô hình/báo cáo khách hàng | Cần bổ sung phần riêng nào? | Mapping, quy tắc tính, owner và kế hoạch kiểm thử |

Data Package là lớp đóng gói kỹ thuật, còn Intelligent Package là lớp thương mại. [SAP Learning: Describing Data Products](https://learning.sap.com/courses/introducing-sap-business-data-cloud/describing-data-products_da15c364-5cfb-465a-9b3a-d65db56fa9ab)

Có core capacity không đồng nghĩa có quyền dùng mọi sản phẩm dữ liệu. Cần xác minh entitlement liên quan. [SAP Help: SAP Business Data Cloud Entitlements](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/sap-business-data-cloud-entitlements?locale=en-US)

Không dùng bài học này làm bảng giá hoặc kết luận pháp lý về hợp đồng. Hồ sơ quyết định chỉ ghi quyền sử dụng nào đã được xác minh và quyền nào còn chờ người có thẩm quyền xác nhận.

### 2.3. Nội dung dựng sẵn không chứng minh chỉ tiêu đã khớp

SAP mô tả intelligent content kết hợp sản phẩm dữ liệu, mô hình trong SAP Datasphere và nội dung tiêu thụ qua SAP Analytics Cloud. Đây là điểm bắt đầu để đánh giá, không phải lý do bỏ qua định nghĩa KPI. [SAP Help: Working with Intelligent Content](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/install-intelligent-applications)

Ví dụ, dashboard có tên “vốn lưu động” nhưng doanh nghiệp cần một định nghĩa nội bộ loại trừ nhóm công ty liên kết. Cần kiểm tra bộ lọc, quan hệ và công thức có thể đáp ứng quy tắc đó hay phải tạo mô hình riêng. Không đổi ý nghĩa KPI chỉ để báo cáo khớp nội dung dựng sẵn.

## 3. Bảy lớp của tính sẵn có

Dùng bảy lớp sau như phương pháp đánh giá của dự án. Đây không phải danh sách trạng thái chính thức trong giao diện SAP.

### 3.1. Có trong danh mục đúng ngữ cảnh

Ghi định danh kỹ thuật, tên hiển thị, phiên bản, tài liệu và ngày kiểm tra. Tên giống nhau không đủ để coi hai đối tượng tương đương. Kết quả tìm kiếm hoặc slide giới thiệu chỉ là ứng viên để kiểm tra tiếp.

Nếu không tìm thấy ứng viên, chưa nên kết luận ngay rằng SAP không cung cấp nó. Lập danh sách cần kiểm tra: phạm vi hỗ trợ, nguồn, quyền sử dụng, quyền người dùng và mức sẵn sàng của landscape. Giao từng câu hỏi cho người phụ trách và chỉ chốt sau khi có bằng chứng; đây là cách chẩn đoán của dự án, không phải danh sách nguyên nhân đầy đủ cho mọi lỗi catalog.

### 3.2. Tương thích với hệ thống nguồn

Ghi chính xác hệ thống và edition của ứng dụng nguồn, phiên bản, môi trường thử nghiệm và các điều kiện liên quan trong tài liệu của đối tượng. Không chuyển kết luận từ một hệ thống demo sang hệ thống sản xuất khác phiên bản.

Thông tin cài intelligent content trong SAP Help có trường nguồn và phiên bản hệ thống tối thiểu; nội dung không thể cài nếu nguồn thấp hơn điều kiện tối thiểu được quy định. Kiểm tra điều kiện của từng đối tượng thay vì áp một mức phiên bản chung cho mọi sản phẩm. [SAP Help: Install Intelligent Content](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/installing-intelligent-content?locale=en-US)

### 3.3. Có entitlement và landscape phù hợp

Xác minh quyền sử dụng và cấu hình landscape bằng người chịu trách nhiệm tương ứng. Phiếu đánh giá cần nêu tenant nào, hệ thống nguồn nào, formation nào nếu áp dụng và ai xác nhận, nhưng không đưa mật khẩu hay dữ liệu nhạy cảm vào tài liệu học tập hoặc ảnh chụp chia sẻ rộng.

Không suy rằng tài khoản quản trị truy cập được một trang thì người phân tích đã có quyền dùng sản phẩm dữ liệu đó trong mô hình.

### 3.4. Có tại vùng triển khai cần dùng

Sự sẵn có của BDC và các thành phần có thể khác nhau theo vùng; ngay trong một thành phần, một số tính năng còn có hạn chế riêng. Tra bảng vùng và chú thích tại thời điểm quyết định, không lấy việc “có BDC ở vùng này” làm bằng chứng cho toàn bộ luồng tiêu thụ. [SAP Help: Data Center Availability in SAP Business Data Cloud](https://help.sap.com/docs/business-data-cloud/product-availability-information/data-center-availability-in-sap-business-data-cloud?q=region)

Trong hồ sơ thử nghiệm, mô tả thành phần cần dùng và các ràng buộc nơi lưu dữ liệu, chuyển dữ liệu hoặc xử lý dữ liệu. Việc đánh giá tuân thủ cần người phụ trách của doanh nghiệp, không chỉ nhóm làm báo cáo.

### 3.5. Kích hoạt/cấp phát và nạp dữ liệu thành công

Phân biệt ba câu hỏi:

1. Đối tượng đã được kích hoạt hoặc cài theo quy trình được hỗ trợ chưa?
2. Lần nạp dữ liệu có hoàn tất và đạt phạm vi dự kiến chưa?
3. Dữ liệu có đúng, đủ và đủ mới cho chỉ tiêu cần bàn giao không?

Theo SAP Help, màn hình Monitoring có thông tin như phiên bản, nguồn, thời điểm chạy, số bản ghi, số bản ghi bị loại, trạng thái nạp và trạng thái vòng đời. Những chỉ báo này hỗ trợ chẩn đoán vận hành, nhưng không tự xác nhận số dư báo cáo đúng. [SAP Help: Monitoring Data and Pipeline Health](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/data-monitoring)

Một sản phẩm “active” không giải quyết được việc thiếu 11 kỳ lịch sử hoặc ánh xạ tiền tệ sai. Cần gắn số liệu vận hành với thử nghiệm nghiệp vụ.

### 3.6. Dùng được theo ngữ nghĩa yêu cầu

Đây thường là lớp dễ bị bỏ sót. Kiểm tra:

- Khóa có phân biệt được công ty, năm tài chính, chứng từ và khoản mục theo nguồn thực tế không?
- Độ hạt là header, item, số dư tổng hợp hay snapshot?
- Có trường cần cho ngày chốt, ngày đến hạn và trạng thái thanh toán không?
- Quan hệ với dữ liệu chủ có làm nhân dòng không?
- Giá trị tiền đi kèm currency nào? Đơn vị số lượng và tỷ giá có rõ không?
- Dữ liệu là trạng thái hiện tại, thay đổi theo thời gian hay ảnh chụp tại kỳ chốt?
- Phần mở rộng của doanh nghiệp có thực sự đi qua đủ sản phẩm và mô hình tiêu thụ không?

Không kết luận về trường tùy biến bằng một quy tắc chung. Cần kiểm tra tài liệu và metadata của đúng đường đi đã chọn, rồi chứng minh bằng giá trị mẫu từ nguồn đến báo cáo.

### 3.7. Người dùng được cấp quyền và vận hành lâu dài

Thử bằng ít nhất hai vai trò nghiệp vụ có phạm vi dữ liệu khác nhau. Kiểm tra cả trường hợp được phép và bị từ chối; thử truy cập mô hình hoặc đường xuất dữ liệu nếu thuộc phạm vi sử dụng đã thống nhất, không chỉ nhìn một trang dashboard.

Đồng thời xác định ai theo dõi nạp thất bại, ai tiếp nhận sai lệch và ai đánh giá tác động khi phiên bản sản phẩm thay đổi. Không nhận bàn giao một đầu vào phân tích mà không có owner vận hành.

## 4. Quy trình đánh giá có cổng chặn

```mermaid
flowchart TD
    A[Chốt chỉ tiêu và dữ kiện đối chiếu] --> B[Tìm ứng viên sản phẩm dữ liệu]
    B --> C[Kiểm tra nguồn phiên bản vùng và entitlement]
    C --> D{Điều kiện bắt buộc đã đủ?}
    D -- Chưa --> E[Ghi blocker và phương án thay thế]
    D -- Đủ --> F[Thử cấp phát và nạp trong phạm vi được duyệt]
    F --> G[Kiểm tra độ hạt lịch sử độ mới và quyền]
    G --> H[Đối chiếu tới chứng từ nguồn]
    H --> I{Đạt tiêu chí nghiệp vụ?}
    I -- Có --> J[Chọn dùng chuẩn hoặc mở rộng có kiểm soát]
    I -- Không --> K[Thu hẹp phạm vi hoặc dùng luồng kết hợp]
    E --> L[Quyết định kèm điều kiện và owner]
    J --> L
    K --> L
```

Các cổng chặn khác với điểm ưu tiên. Ví dụ, không đủ quyền sử dụng hoặc không đáp ứng ràng buộc dữ liệu bắt buộc thì chưa thể chọn triển khai chỉ vì tổng điểm lợi ích cao.

### Bước 1: Khóa phạm vi thử nghiệm

Chọn một số công ty, khoảng thời gian và loại chứng từ đủ để có trường hợp bình thường lẫn ngoại lệ. Ghi rõ vì sao mẫu thử có khả năng phát hiện vấn đề. Mẫu nhỏ thuận lợi cho đối chiếu, nhưng không chứng minh hiệu năng toàn bộ dữ liệu.

### Bước 2: Lập ma trận đáp ứng

Mỗi yêu cầu cần một trạng thái rõ ràng:

- **Đã chứng minh:** có tài liệu và kết quả thử đúng landscape.
- **Cần mở rộng:** thiếu trong chuẩn nhưng đã có giải pháp được thử với owner.
- **Chưa xác minh:** chưa đủ bằng chứng; không được tính là đã đáp ứng.
- **Không đáp ứng:** thất bại ở cổng bắt buộc hoặc không có phương án trong phạm vi hiện tại.

Không dùng dấu “có” cho cả tài liệu quảng bá, metadata và thử nghiệm thành công. Ba mức bằng chứng này không tương đương.

### Bước 3: Kiểm tra đường truy vết và đối chiếu

Tối thiểu giữ một bộ đối chiếu gồm:

- Bộ lọc và thời điểm nguồn được chốt.
- Định danh dữ liệu/phiên bản và thời điểm nạp của ứng viên.
- Quy tắc tính cùng tiền tệ, dấu số tiền và loại trừ nghiệp vụ.
- Tổng số dòng ở từng độ hạt cần kiểm tra.
- Tổng số tiền và danh sách khóa chênh lệch, không chỉ một tỷ lệ tổng hợp.
- Nguyên nhân, người xử lý và kết quả thử lại của từng chênh lệch.

Không đối chiếu nguồn lúc 08:00 với BDC nạp đến 07:00 rồi quy mọi chênh lệch thành lỗi mô hình. Ngược lại, không dùng “độ trễ” để bỏ qua một sai lệch tồn tại sau khi hai bên đã có cùng mốc dữ liệu.

### Bước 4: Kiểm tra điểm yếu có chủ đích

Chọn ít nhất các tình huống: chứng từ điều chỉnh, khoản mục thanh toán sau ngày chốt, bản ghi có tiền tệ khác, dữ liệu chủ thay đổi, người dùng không có quyền công ty và sự cố nạp một phần. Mỗi tình huống phải có kỳ vọng trước khi chạy.

### Bước 5: Ra quyết định theo mức sử dụng lại thực tế

| Kết luận | Khi nào phù hợp? | Điều phải ghi kèm |
|---|---|---|
| Dùng chuẩn | Đầu vào và chỉ tiêu chuẩn đã khớp bằng chứng thử | Phạm vi, phiên bản, owner, giới hạn |
| Dùng chuẩn và mở rộng | Phần thiếu có ranh giới rõ, bổ sung đã kiểm chứng | Trách nhiệm phần chuẩn/phần riêng, chi phí vận hành |
| Kiến trúc kết hợp | Một số đầu ra dùng BDC, phần khác dựa vào kho hoặc luồng hiện có | Ranh giới nguồn chuẩn và quy tắc đối chiếu xuyên luồng |
| Chưa chọn cho phạm vi này | Có cổng bắt buộc chưa vượt hoặc bằng chứng chưa đủ | Blocker, điều kiện đánh giá lại, giải pháp tạm được chấp thuận |

“Chưa chọn” là kết quả hợp lệ. Không cần ép mọi yêu cầu vào BDC để chứng minh dự án thành công.

## 5. Sản phẩm mẫu: ma trận bằng chứng của một báo cáo công nợ

Tình huống dưới đây hoàn toàn giả lập. Các mã `DP-AR-DEMO`, `DP-CUSTOMER-DEMO` là mã trong hồ sơ bài tập, **không phải tên hay ID sản phẩm được SAP xác nhận có sẵn**. Người học phải thay bằng định danh thật sau khi kiểm tra catalog và tài liệu của landscape.

Doanh nghiệp Minh An muốn báo cáo số tiền còn mở theo công ty và khách hàng lúc 08:00. Phạm vi thử là một công ty, tiền tệ công ty VND, hai ngày chốt cuối tháng. Trưởng tài chính yêu cầu tái hiện đúng số dư tại ngày chốt; chuyên viên chỉ được xem công ty đã cấp.

### 5.1. Yêu cầu và bằng chứng giả lập thu được

| ID | Yêu cầu | Ứng viên/kiểm tra | Kết quả giả lập | Đánh giá |
|---|---|---|---|---|
| R1 | Khoản mục công nợ và khóa không trùng | `DP-AR-DEMO`; đối chiếu khóa | 120 khoản mục, khóa đầy đủ theo thiết kế nguồn | Đã chứng minh trong mẫu |
| R2 | Tên khách hàng đúng ngôn ngữ, không nhân dòng | `DP-CUSTOMER-DEMO`; join trước/sau | Lần đầu thành 144 dòng; sau bổ sung điều kiện ngôn ngữ còn 120 | Cần dùng mapping đã sửa |
| R3 | Số tiền tiền tệ công ty | Metadata và đối chiếu theo khóa | Có amount VND riêng; không dùng amount tiền tệ giao dịch | Đã chứng minh trong mẫu |
| R4 | Tái hiện số dư cuối tháng trước | Khoản mục có thanh toán sau ngày chốt | Trạng thái hiện tại chưa đủ chứng minh số dư ngày chốt | Chưa đáp ứng bằng luồng thử hiện tại |
| R5 | Hoàn tất trước 08:00 | Hai lần chạy thử ngày thường | Hoàn tất 07:35 và 07:42 | Đạt mẫu; cần thử ngày cao điểm |
| R6 | Quyền theo công ty | Hai user nghiệp vụ | User A bị chặn đúng tại báo cáo nhưng thử xuất dữ liệu chưa chạy | Chưa xác minh hết |
| R7 | Có thể dùng trên nguồn/vùng và quyền sử dụng đã duyệt | Hồ sơ kỹ thuật và thương mại | Giả định hồ sơ thử nghiệm đã được người có thẩm quyền xác nhận | Cổng thử nghiệm đạt theo giả định |

R4 và R6 không thể đổi thành “có” chỉ vì dashboard hiển thị được. R2 cho thấy có dữ liệu chủ không đồng nghĩa đã nối đúng.

### 5.2. Đối chiếu số tiền bằng mẫu nhỏ có ngoại lệ

Chủ nghiệp vụ cung cấp bộ dữ liệu học tập cho ngày chốt 30/11. Tất cả số tiền dưới đây tính theo VND và đã thống nhất dấu trước khi cộng:

| Khóa khoản mục giả lập | Diễn giải | Số tiền tại ngày chốt |
|---|---|---:|
| A-001 | Hóa đơn chưa thanh toán | 120.000.000 |
| A-002 | Hóa đơn được thanh toán vào 02/12 | 80.000.000 |
| A-003 | Hóa đơn còn mở | 50.000.000 |
| A-004 | Khoản giảm trừ còn mở, đã nằm trong phạm vi đối chiếu | -10.000.000 |
| **Tổng tại 30/11** | | **240.000.000** |

Nếu ngày 03/12 chỉ lọc những khoản “đang mở hiện tại”, A-002 có thể không còn trong tập kết quả. Khi đó tổng của cách lọc này là:

`120.000.000 + 50.000.000 - 10.000.000 = 160.000.000 VND`.

Chênh lệch với ngày chốt là `240.000.000 - 160.000.000 = 80.000.000 VND`, đúng bằng A-002. Đây là lỗi chọn ngữ nghĩa thời gian, không nhất thiết là mất dữ liệu khi truyền tải.

Để kết luận sản phẩm đủ cho lịch sử, cần chứng minh nó cùng các quan hệ/trường thời gian và quy tắc xử lý có thể tái hiện ngày chốt. Nếu không đủ, phương án phải được thiết kế rõ: bổ sung đầu vào phù hợp, sử dụng mô hình lịch sử đang được quản trị trong kho hiện có, hoặc xây cơ chế snapshot cho các kỳ tương lai. Snapshot bắt đầu hôm nay **không tự tái tạo** được 12 tháng lịch sử đã thiếu.

### 5.3. Ba điểm phân tích quyết định

**Điểm thứ nhất: chi phí bỏ được phải có bằng chứng.** Nếu sản phẩm chuẩn đã đáp ứng đầu vào khoản mục và metadata, nhóm có thể giảm một phần công việc xây trích xuất cho đúng phạm vi được hỗ trợ. Tuy nhiên, không được tính phần mô hình ngày chốt và phân quyền chưa thử là công việc đã tiết kiệm.

**Điểm thứ hai: tổng tiền đúng không chứng minh join đúng.** Một join nhân dòng có thể bị che bởi bộ lọc hoặc phép tổng hợp sau đó. So sánh số dòng trước/sau, số khóa phân biệt và cardinality thực tế; giải quyết dữ liệu chủ nhiều ngôn ngữ hoặc nhiều khoảng hiệu lực trước khi nghiệm thu.

**Điểm thứ ba: bằng chứng quyền cần đi tới đường tiêu thụ.** Thử không thấy dữ liệu công ty B trên một trang chưa chứng minh cùng user không đọc được qua mô hình khác hay xuất dữ liệu được cho phép trong ứng dụng. Phải kiểm thử các đường dùng thật nằm trong phạm vi bàn giao.

### 5.4. Kết luận mẫu và điều kiện mở lại

> Chưa chọn luồng thử hiện tại làm nguồn duy nhất cho báo cáo công nợ lịch sử. Có thể tiếp tục thử nghiệm báo cáo hiện tại trên BDC trong phạm vi một công ty, nhưng chưa nghiệm thu sản xuất. Hai điều kiện còn thiếu là cách tái hiện ngày chốt được đối chiếu theo khóa và kiểm thử quyền trên các đường tiêu thụ đã thống nhất. Báo cáo lịch sử tiếp tục dùng kho đã được doanh nghiệp chấp thuận cho đến khi có quyết định thay thế.

Đây là kết luận của tình huống giả lập, không phải nhận định rằng BDC nói chung không hỗ trợ lịch sử. Nó chỉ phản ánh bằng chứng của luồng được thử.

Hồ sơ bàn giao cần có bảng blocker như sau:

| Blocker | Owner theo vai trò | Bằng chứng đóng blocker |
|---|---|---|
| Chưa chứng minh ngày chốt | Chủ dữ liệu công nợ và người thiết kế mô hình | Hai kỳ thử có thanh toán sau ngày chốt, đối chiếu theo khóa đạt |
| Quyền xuất dữ liệu chưa thử | Quản trị phân quyền và chủ báo cáo | User có/không quyền cho kết quả đúng ở các đường được bàn giao |
| Chưa thử ngày cao điểm | Vận hành dữ liệu | Một chu kỳ đại diện đạt giờ hoàn tất và có quy trình xử lý trễ |

## 6. Lượng hóa độ phủ nhưng không để điểm số che blocker

Có thể dùng chỉ số nội bộ để so sánh ứng viên. Đây là công cụ quyết định của dự án, không phải KPI hay thuật toán chuẩn của SAP.

Ví dụ, đặt trọng số cho tám yêu cầu: độ hạt 15, ngữ nghĩa tiền 15, lịch sử 20, độ mới 10, phân quyền 15, tương thích nguồn 10, vận hành 10, tái sử dụng 5. Tổng trọng số bằng 100.

Chỉ ghi điểm cho yêu cầu đã có bằng chứng đạt trong phạm vi thử. Các trạng thái “chưa xác minh” và “cần mở rộng nhưng chưa thử” không được coi là đạt. Không cho nửa điểm chỉ vì slide giới thiệu nói có khả năng.

Công thức minh họa:

`Độ phủ đã chứng minh = Tổng trọng số các yêu cầu đạt / Tổng trọng số yêu cầu thuộc phạm vi × 100%`.

Nếu ba yêu cầu chưa đạt là lịch sử 20, phân quyền 15 và vận hành 10, độ phủ mới là `55/100 = 55%`. Ngay cả khi đạt 90%, một cổng bắt buộc về quyền truy cập vẫn có thể chặn bàn giao.

Đánh giá kinh tế nên tách ít nhất bốn phần:

1. Công sức xây đầu vào được loại bỏ nhờ tái sử dụng đã chứng minh.
2. Công sức mô hình, kiểm thử và mở rộng vẫn phải làm.
3. Chi phí triển khai, năng lực dịch vụ, quyền sử dụng và vận hành đã có cơ sở xác nhận.
4. Rủi ro hoặc công việc phát sinh từ thay đổi phiên bản, bổ sung nguồn và xử lý chênh lệch.

Không điền giá dịch vụ ước đoán từ tên sản phẩm. Nếu chưa có cơ sở thương mại, ghi “chưa xác minh” và nêu ai cần cung cấp.

## 7. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong báo cáo | Cách sửa có thể kiểm chứng |
|---|---|---|
| Có tên sản phẩm trong catalog nên đánh dấu dùng được | Bỏ qua nguồn, entitlement hoặc vùng | Gắn mỗi ứng viên với landscape và bằng chứng qua từng cổng |
| Coi data product là KPI hoàn chỉnh | Công thức nội bộ không khớp dashboard | Tách đầu vào dữ liệu khỏi mô hình chỉ tiêu, đối chiếu định nghĩa |
| Lọc trạng thái hiện tại để tính số dư ngày quá khứ | Loại khoản đã thanh toán sau ngày chốt | Thử ca biên và chứng minh mô hình lịch sử trước khi chấp nhận |
| Nối dữ liệu chủ bằng mã mà bỏ ngôn ngữ/hiệu lực | Nhân dòng, tăng sai tổng tiền | Định nghĩa cardinality và kiểm tra số dòng, khóa trước/sau join |
| Cộng các amount khác tiền tệ | Tổng vô nghĩa hoặc sai quy đổi | Chọn đúng trường currency và quy tắc chuyển đổi, thử dữ liệu đa tiền tệ |
| Thử bằng admin và suy ra user nghiệp vụ sẽ đúng | Rò rỉ hoặc thiếu dữ liệu theo công ty | Dùng user có quyền và không quyền, thử cả đường xuất thuộc phạm vi |
| Thấy nạp thành công rồi nghiệm thu số liệu | Pipeline đúng kỹ thuật nhưng sai nghiệp vụ | Đối chiếu khóa, số tiền và mốc dữ liệu với nguồn |
| Chọn sản phẩm trên roadmap làm đầu vào chắc chắn | Kế hoạch phụ thuộc thứ chưa có trong môi trường | Ghi là phụ thuộc chưa xác minh, có điều kiện mở lại và phương án dự phòng |

## 8. Bài thực hành

Các bài dưới đây dùng tình huống Minh An; không cần truy cập tenant thật. Mỗi bài có thể giải độc lập từ dữ kiện trong đề và bài học, không phải lấy kết quả của bài trước làm đầu vào.

### Bài 1: Biến nhu cầu thành ma trận

Từ yêu cầu công nợ lúc 08:00, lập tám dòng yêu cầu. Mỗi dòng có trường dữ liệu cần, phép kiểm chứng và bằng chứng có thể đóng yêu cầu. Phải có ít nhất một yêu cầu về lịch sử và một yêu cầu về phân quyền.

### Bài 2: Chẩn đoán sai lệch ngày chốt

Dùng bốn khoản mục ở mục 5.2. Tính tổng ngày 30/11 và tổng của phép lọc “còn mở vào 03/12”. Chỉ ra khóa gây chênh lệch; viết một tiêu chí nghiệm thu để tránh lỗi này tái diễn. Không đề xuất tạo snapshot hôm nay như cách khôi phục tự động kỳ trước.

### Bài 3: Thiết kế đối chiếu join

Bảng khoản mục có 120 dòng và 120 khóa phân biệt; sau join tên khách hàng có 144 dòng nhưng vẫn 120 khóa khoản mục phân biệt. Viết ba phép kiểm tra và cách xác định nguyên nhân. Nêu vì sao chỉ `COUNT DISTINCT` khóa khoản mục chưa đủ.

### Bài 4: Viết quyết định có điều kiện

Giả định nguồn/vùng/entitlement đã qua kiểm tra, số liệu hiện tại khớp, nhưng lịch sử và quyền xuất dữ liệu chưa chứng minh. Viết quyết định tối đa 150 từ, gồm phạm vi có thể tiếp tục, phạm vi chưa được bàn giao và hai bằng chứng cần bổ sung.

## 9. Câu hỏi tự kiểm tra

1. Vì sao nhìn thấy một sản phẩm dữ liệu trong catalog chưa đủ để chọn làm nguồn báo cáo?
2. Data Package và Intelligent Package trả lời hai câu hỏi khác nhau nào?
3. Nêu khác biệt giữa trạng thái nạp thành công và phép đối chiếu nghiệp vụ thành công.
4. Vì sao snapshot tạo từ hôm nay không tự chứng minh báo cáo cuối tháng trước?
5. Khi nào nên kết luận dùng kiến trúc kết hợp thay vì buộc mọi báo cáo đi qua một luồng BDC?

## 10. Gợi ý tự đối chiếu

<details>
<summary>Gợi ý Bài 1 đến Bài 4</summary>

**Bài 1.** Ma trận tám dòng mẫu dưới đây là hồ sơ cần kiểm chứng, không khẳng định sản phẩm giả lập đã có đủ trường hoặc đã đáp ứng mọi yêu cầu.

| Yêu cầu | Dữ liệu hoặc thông tin cần có | Phép kiểm chứng | Bằng chứng đóng yêu cầu |
|---|---|---|---|
| Độ hạt và khóa khoản mục | Hệ thống nguồn, công ty, năm tài chính, chứng từ, khoản mục theo khóa nguồn thực tế | Đối chiếu khóa nguồn và kiểm tra trùng trước/sau join | Mapping khóa được duyệt và mẫu không trùng, không mất khóa |
| Tiền tệ và dấu | Amount tiền tệ công ty, mã tiền tệ, quy tắc dấu | Tính lại các khoản dương/âm trong một phạm vi VND | Bảng đối chiếu từng khóa và tổng 240.000.000 VND tại ngày chốt mẫu |
| Ngày chốt | Ngày hạch toán, thông tin thanh toán/đối trừ và quy tắc xác định khoản còn mở | Thử A-002 được thanh toán sau 30/11 | A-002 vẫn phản ánh 80.000.000 VND tại 30/11, không bị loại bởi trạng thái 03/12 |
| Lịch sử 12 kỳ | Trạng thái hoặc lịch sử đủ để tái dựng từng kỳ yêu cầu | Đối chiếu từng kỳ, có ca thay đổi sau ngày chốt | Bộ 12 kỳ khớp nguồn đã thống nhất; hai kỳ thử ban đầu chưa đủ đóng yêu cầu này |
| Hoàn tất trước 08:00 | Giờ hoàn tất và mốc dữ liệu nguồn tương ứng | Chạy chu kỳ đại diện, có ngày cao điểm, đối chiếu cùng mốc | Log đạt hạn chót và số liệu khớp; hai lần chạy ngày thường chỉ là bằng chứng ban đầu |
| Quyền theo công ty | Phạm vi công ty được cấp và đường tiêu thụ được bàn giao | Thử user có/không quyền trên báo cáo, mô hình và xuất dữ liệu thuộc phạm vi | Kết quả dương/âm đúng, không lộ chi tiết hay tổng hợp của công ty ngoài quyền |
| Nguồn, vùng và entitlement | Edition/phiên bản nguồn, thành phần/vùng, quyền sử dụng và landscape áp dụng | Đối chiếu điều kiện của đúng ứng viên với xác nhận kỹ thuật và thương mại | Hồ sơ tương thích và xác nhận của người có thẩm quyền, không chỉ ảnh catalog |
| Owner và xử lý nạp lỗi | Vai trò chịu trách nhiệm, trạng thái nạp, khóa chênh lệch và đường tiếp nhận sự cố | Mô phỏng một lần nạp lỗi hoặc chưa hoàn tất rồi thử lại | Quy trình được tiếp nhận, đầu mối rõ và kết quả đối chiếu sau khôi phục |

Mỗi yêu cầu cần bằng chứng riêng vì một dashboard hiển thị được không chứng minh cả lịch sử, quyền và khả năng vận hành.

**Bài 2.** Ngày 30/11 có tổng 240.000.000 VND; lọc còn mở tại 03/12 cho 160.000.000 VND theo dữ kiện. Khóa A-002, 80.000.000 VND, bị loại do đã thanh toán sau ngày chốt. Tiêu chí mẫu: với ngày chốt 30/11 và cùng phạm vi, A-002 vẫn được phản ánh đúng số tiền tại ngày chốt; tổng 240.000.000 VND và từng khóa khớp nguồn đã chốt. Cần một cách tái hiện lịch sử được chứng minh, không chỉ snapshot mới.

**Bài 3.** Kiểm tra số dòng trước/sau join; nhóm theo khóa khoản mục để tìm khóa có nhiều hơn một dòng; kiểm tra bảng dữ liệu chủ theo mã, ngôn ngữ và khoảng hiệu lực để nhận diện quan hệ một-nhiều. So sánh tổng amount theo khóa trước/sau khi sửa join. `COUNT DISTINCT` vẫn bằng 120 khi một số khóa bị nhân dòng, nên nó không tự phát hiện việc amount bị cộng lặp.

**Bài 4.** Quyết định mẫu, dưới 150 từ:

> Tiếp tục thử báo cáo số dư hiện tại trên BDC trong công ty và các đường xem đã kiểm chứng; chưa nghiệm thu sản xuất cho báo cáo lịch sử hoặc đường xuất dữ liệu chưa thử. Trước khi mở rộng, chủ dữ liệu phải cung cấp đối chiếu theo khóa tại ngày chốt, gồm khoản thanh toán sau ngày chốt; quản trị phân quyền phải cung cấp kết quả xuất dữ liệu của user có và không có quyền công ty. Trong thời gian chờ, báo cáo lịch sử tiếp tục dùng kho đã được doanh nghiệp chấp thuận. Đánh giá lại sau khi hai bằng chứng đạt và owner xác nhận phạm vi bàn giao.

Quyết định này giữ phần đã chứng minh nhưng chặn phần chưa đủ bằng chứng, thay vì kết luận BDC nói chung không hỗ trợ lịch sử.

</details>

<details>
<summary>Gợi ý Câu hỏi tự kiểm tra 1 đến 5</summary>

1. Catalog chỉ hỗ trợ phát hiện ứng viên; còn phải kiểm tra nguồn/phiên bản, vùng, entitlement, cấp phát, dữ liệu thực, ngữ nghĩa, quyền và khả năng vận hành.
2. Data Package là nhóm kỹ thuật để quản lý sản phẩm dữ liệu; Intelligent Package liên quan lớp thương mại. Cần kiểm tra quyền sử dụng phù hợp, không suy từ việc có capacity.
3. Nạp thành công phản ánh một quá trình kỹ thuật; đối chiếu nghiệp vụ kiểm tra đúng phạm vi, khóa, thời gian, currency, quy tắc và số tiền so với nguồn chuẩn. Hai loại bằng chứng bổ sung chứ không thay nhau.
4. Snapshot mới ghi nhận trạng thái từ mốc bắt đầu hoặc các mốc đã có dữ liệu; nó không tạo lại các trạng thái cũ đã không được giữ đủ. Cần nguồn hoặc lịch sử đủ điều kiện để tái dựng kỳ trước.
5. Khi các đầu ra có độ hạt, lịch sử, độ mới hay phụ thuộc khác nhau, và luồng hiện có vẫn phục vụ một phần tốt hơn trong phạm vi đã kiểm chứng. Quyết định phải chỉ rõ ranh giới nguồn chuẩn và quy tắc đối chiếu, tránh hai tổng khác nhau cùng được coi là chuẩn.

</details>

## 11. Checklist trước khi chốt khuyến nghị

- [ ] Chỉ tiêu, độ hạt, ngày chốt và bộ lọc đã được chủ nghiệp vụ xác nhận.
- [ ] Mỗi ứng viên có định danh, phiên bản, tài liệu và ngày kiểm tra.
- [ ] Đã tách Data Package, Intelligent Package và intelligent content.
- [ ] Đã kiểm tra nguồn/edition/phiên bản và vùng cho đúng luồng cần dùng.
- [ ] Entitlement và điều kiện landscape đã có xác nhận phù hợp.
- [ ] Khóa, quan hệ, currency, dấu số tiền và đơn vị đo được kiểm chứng.
- [ ] Lịch sử được thử bằng ca có sự kiện xảy ra sau ngày chốt.
- [ ] Độ mới được gắn với giờ hoàn tất và mốc dữ liệu đối chiếu.
- [ ] Có thử quyền được phép, bị từ chối và đường tiêu thụ thuộc phạm vi.
- [ ] Tổng tiền và chênh lệch theo khóa được giải thích, không chỉ khớp một dashboard.
- [ ] Blocker, owner, điều kiện thử lại và phương án dự phòng được ghi rõ.
- [ ] Kết luận không dựa vào roadmap hoặc khả năng chưa có bằng chứng.

## 12. Tài liệu tham khảo và phạm vi bằng chứng

Nguồn SAP được kiểm tra ngày 17/12/2026. Danh mục, tên giao diện, điều kiện và khả năng theo phiên bản có thể thay đổi; khi áp dụng phải tra lại đúng tài liệu và tenant. Các ma trận, số liệu Minh An, trọng số và tiêu chí thử trong bài là ví dụ/phương pháp thiết kế bài học, không phải nội dung chuẩn hay cam kết thương mại của SAP.

1. [SAP Learning: Describing Data Products](https://learning.sap.com/courses/introducing-sap-business-data-cloud/describing-data-products_da15c364-5cfb-465a-9b3a-d65db56fa9ab): khái niệm, lớp đóng gói và cách phát hiện sản phẩm dữ liệu.
2. [SAP Help: SAP Business Data Cloud Entitlements](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/sap-business-data-cloud-entitlements?locale=en-US): kiểm tra quyền sử dụng theo loại năng lực và giải pháp liên quan.
3. [SAP Help: Working with Intelligent Content](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/install-intelligent-applications): vai trò và cấu phần của nội dung dựng sẵn.
4. [SAP Help: Install Intelligent Content](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/installing-intelligent-content?locale=en-US): nguồn, phiên bản tối thiểu và thuộc tính đối tượng cần kiểm tra.
5. [SAP Help: Data Center Availability in SAP Business Data Cloud](https://help.sap.com/docs/business-data-cloud/product-availability-information/data-center-availability-in-sap-business-data-cloud?q=region): khác biệt theo vùng và thành phần; phải kiểm tra chú thích hiện hành.
6. [SAP Help: Monitoring Data and Pipeline Health](https://help.sap.com/docs/business-data-cloud/administering-sap-business-data-cloud/data-monitoring): bằng chứng vận hành cho nạp dữ liệu và vòng đời; không thay thế đối chiếu nghiệp vụ.
