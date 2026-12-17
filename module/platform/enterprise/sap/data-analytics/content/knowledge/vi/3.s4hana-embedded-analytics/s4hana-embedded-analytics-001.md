# Xác minh ứng dụng phân tích theo edition và phiên bản S/4HANA

> Một ứng dụng có trong danh mục SAP chưa chứng minh rằng nó dùng được trên hệ thống đang triển khai. Phải gắn kết luận với đúng edition, release và cấu hình thực tế, rồi kiểm chứng bằng tài khoản đúng quyền và bộ số liệu có thể đối chiếu về chứng từ nguồn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập hồ sơ nhận diện hệ thống và ứng dụng để không nhầm Public Edition với Private Edition hoặc on-premise.
- Tra cứu ứng dụng theo đúng sản phẩm và release, lưu được dấu vết về chức năng, điều kiện triển khai và vòng đời.
- Tách bằng chứng ứng dụng được cung cấp, đã cấu hình, được cấp quyền và đáp ứng chỉ tiêu nghiệp vụ.
- Thiết kế ca kiểm tra số liệu, điều hướng và quyền truy cập cho một ứng dụng phân tích nhúng.
- Viết kết luận chấp nhận có phạm vi, đồng thời chỉ ra trường hợp phải kiểm tra lại sau thay đổi.

## 1. Xác minh điều gì trước khi cam kết “dùng app chuẩn”?

Trong một buổi làm việc, kế toán đề nghị: “Bên kia có màn hình công nợ, mình dùng app đó luôn”. Một ảnh chụp có thể giúp tìm ứng viên, nhưng còn thiếu danh tính sản phẩm, phiên bản, loại dữ liệu, phạm vi quyền và điều kiện vận hành.

Một đề xuất có thể thất bại ở nhiều tầng khác nhau:

| Tầng cần chứng minh | Câu hỏi kiểm tra | Điều chưa được chứng minh bởi tầng trước |
|---|---|---|
| Phạm vi nghiệp vụ | App có phục vụ câu hỏi cần quyết định không? | Có chữ “receivable” chưa chắc đúng chỉ tiêu hoặc ngày chốt |
| Sản phẩm và release | App được cung cấp cho đúng edition/release mục tiêu không? | Có trong một sản phẩm khác không chứng minh tương thích |
| Điều kiện thực tế | Các thành phần, nội dung và điều kiện triển khai có đáp ứng không? | Tài liệu có app không có nghĩa hệ thống đã sẵn sàng |
| Truy cập chức năng | Người dùng đại diện mở và thực hiện thao tác cần thiết được không? | Admin mở được không chứng minh người dùng nghiệp vụ dùng được |
| Dữ liệu và quyền nguồn | Kết quả có đúng phạm vi được phép, và truy về đúng nguồn không? | Tile xuất hiện không chứng minh số liệu hoặc quyền chi tiết đúng |
| Nghiệm thu | Bộ kiểm tra có đạt hợp đồng nghiệp vụ đã chốt không? | Không gặp lỗi kỹ thuật vẫn có thể tính sai số |

Các tầng này là mô hình kiểm chứng dùng trong bài, không phải tên những trạng thái hệ thống SAP tự cung cấp. Nhóm dự án phải chỉ ra bằng chứng của từng tầng thay vì gộp tất cả vào một ô “Available”.

Sản phẩm cần bàn giao là **hồ sơ xác minh ứng dụng**, gồm danh tính hệ thống, danh tính app, bằng chứng đúng phiên bản, các điều kiện còn thiếu, ma trận người dùng, bộ số kiểm soát và kết luận có người chịu trách nhiệm.

## 2. Nhận diện hệ thống trước khi chọn tài liệu

### 2.1. Edition và release là hai trục khác nhau

Không viết cấu hình mục tiêu bằng một chuỗi chung chung như “S/4 mới nhất”. Tối thiểu cần ghi:

| Thông tin | Cách ghi đủ để kiểm tra lại |
|---|---|
| Dòng sản phẩm/edition | Tên sản phẩm chính thức mà đội quản trị xác nhận |
| Release | Mã release đang cài hoặc release mục tiêu đã được phê duyệt |
| Mức cập nhật | FPS/SPS hoặc mức cập nhật thích hợp với sản phẩm, nếu có liên quan |
| Hệ thống và môi trường | Mã hệ thống, client/tenant khi áp dụng; DEV, TEST hay PROD |
| Phạm vi tổ chức | Công ty, đơn vị và phạm vi dữ liệu dự kiến kiểm tra |
| Dạng ứng dụng | App giao dịch, app phân tích, query, KPI/report hoặc story đang được xét |
| Nguồn nhận diện | Bản kiểm kê hệ thống hoặc xác nhận có ngày của quản trị viên |

Không phải mọi edition đều sử dụng cùng cơ chế cập nhật hoặc cùng tên trường phiên bản. Ghi đúng những gì có trong thông tin hệ thống và tài liệu tương ứng; không tự điền FPS cho một mô hình phát hành không dùng cách đó.

Một hệ thống thử nghiệm đã nâng cấp trong khi production chưa nâng cấp là **hai đích xác minh khác nhau**. Kết quả tốt ở môi trường thử nghiệm chỉ chứng minh cho cấu hình đã thử, không tự động mở rộng sang production.

### 2.2. Nhầm edition thường kéo theo nhầm cách triển khai

Các trang sản phẩm SAP Help phân biệt SAP S/4HANA Cloud Public Edition với SAP S/4HANA và tài liệu triển khai liên quan. Khi tra cứu, chọn đúng trang sản phẩm và phiên bản trước khi đọc hướng dẫn chức năng hoặc cấu hình. Không sao chép một bước dành cho on-premise sang Public Edition chỉ vì tên app giống nhau. Xem [trang sản phẩm Public Edition](https://help.sap.com/docs/r/product/SAP_S4HANA_CLOUD) và [trang SAP S/4HANA](https://help.sap.com/docs/r/p/SAP_S4HANA_ON-PREMISE).

Ví dụ một hướng dẫn có công việc cấu hình hệ thống không thể thực hiện theo cùng cách trong một môi trường được quản lý khác. Hãy ghi “điều kiện triển khai chưa xác minh cho đích này”, chuyển đúng người phụ trách xem xét, thay vì thử thay đổi hệ thống để ép hướng dẫn chạy.

Bài này không yêu cầu cài phần mềm, kích hoạt dịch vụ hay cấp thêm quyền thật. Người học lập và kiểm chứng hồ sơ bằng chứng; thao tác thay đổi phải theo quyền hạn và quy trình riêng của hệ thống.

### 2.3. Ghi đích hiện tại và đích sau nâng cấp riêng

| Mục | Đích hiện tại | Đích dự kiến |
|---|---|---|
| Sản phẩm/release | Lấy từ kiểm kê đã duyệt | Lấy từ kế hoạch nâng cấp đã duyệt |
| App cần dùng | Định danh đang vận hành | Định danh ứng viên hoặc successor đã xác minh |
| Điều kiện cần kiểm tra | Cấu hình, quyền, dữ liệu hiện có | Điều kiện thay đổi và ca hồi quy |
| Trạng thái bằng chứng | Đã thử hoặc chưa thử trên đích hiện tại | Chưa được coi là đạt trước khi thử ở đích mới |

Không chỉnh hồ sơ hiện tại thành release tương lai rồi giữ nguyên kết quả kiểm thử cũ. Bằng chứng phải còn truy được về môi trường thực sự tạo ra nó.

## 3. Tra cứu app bằng danh tính ổn định, không chỉ bằng tên

### 3.1. Cách dùng SAP Fiori Apps Reference Library

SAP mô tả thư viện ứng dụng là nguồn tra cứu tính năng và thông tin triển khai. Một app có thể xuất hiện ở nhiều sản phẩm/release nhưng phần thông tin áp dụng có thể khác. Tài liệu SAP Learning hướng dẫn chọn sản phẩm trước rồi release, và chỉ sau đó xem các phần thông tin tương ứng. Xem [Explaining Application Types](https://learning.sap.com/courses/learning-the-basics-of-sap-fiori/explaining-application-types_cbee34f0-8b7c-41b7-9be0-e8f7a733441b).

Một lượt tra cứu nên có thứ tự sau:

1. Xuất phát từ câu hỏi nghiệp vụ và app ứng viên, không chọn chỉ vì ảnh đẹp.
2. Mở thư viện từ [cổng chính thức SAP Fiori Apps Reference Library](https://www.sap.com/fiori-apps-library).
3. Chọn đúng dòng sản phẩm/edition và release mục tiêu theo giao diện hiện hành.
4. Xác định đúng app và định danh được thư viện hiển thị; phân biệt phiên bản ứng dụng nếu có.
5. Ghi chức năng cần dùng, điều kiện triển khai liên quan và tài liệu app được liên kết.
6. Kiểm tra thông tin lifecycle, successor hoặc ghi chú giới hạn nếu có.
7. Lưu đường dẫn cùng ngày tra cứu và ngữ cảnh sản phẩm/release đã chọn.

Giao diện thư viện có thể được SAP thay đổi. Không biến vị trí nút hoặc tên tab trong một ảnh cũ thành yêu cầu bất biến. Điều cần giữ là danh tính app và ngữ cảnh sản phẩm/release của bằng chứng.

### 3.2. Các trường không được thay cho nhau

| Trường | Vai trò | Sai lầm cần tránh |
|---|---|---|
| Tên hiển thị | Giúp người dùng nhận ra app | Dùng tên đã dịch làm khóa duy nhất |
| App ID/định danh chính thức | Liên kết hồ sơ với đúng đối tượng trong thư viện | Tự suy một mã Fxxxx từ tên chức năng |
| Phiên bản ứng dụng | Phân biệt app cũ/mới hoặc cách giao diện được cung cấp | Gộp app gốc và successor thành cùng một đối tượng |
| Sản phẩm/release đã chọn | Xác định phần thông tin triển khai được áp dụng | Giữ bộ lọc mặc định rồi chụp màn hình |
| Query/model liên quan | Giúp xem đường đi dữ liệu và phạm vi chức năng | Cho rằng biết query là đã đủ xác minh app |
| Đối tượng điều hướng | Xác định thao tác từ kết quả đến nguồn cần kiểm tra | Suy mọi app đều mở được tất cả chứng từ liên quan |

Một mã kỹ thuật có thể được tìm thấy trong tài liệu nhưng không được phép sử dụng theo cách dự án muốn. Ngược lại, không tìm thấy bằng tên dịch không đủ để kết luận app không tồn tại. Thử định danh, tên gốc và bộ lọc đúng, rồi ghi phần bằng chứng còn thiếu.

### 3.3. Vòng đời và thay thế không chỉ là đổi tên

Tài liệu [App Lifecycle, Replacement, and Deprecation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/5efa551420f24d738131134c8101168a.html) của **Public Edition** phân biệt việc có ứng dụng kế nhiệm với việc ngừng khuyến nghị sử dụng app cũ. Một app chưa biến mất khỏi launchpad vẫn có thể cần kế hoạch chuyển đổi. Đọc nội dung đúng edition và release để biết hành động phù hợp; không suy thời điểm xóa từ một thông báo chung hoặc áp chính sách vòng đời Public Edition cho Private Edition/on-premise.

Khi có successor, hồ sơ chuyển đổi cần giữ ít nhất ba phép so sánh:

- **Chức năng:** bộ lọc, chiều phân tích, export và điều hướng mà người dùng thực sự cần.
- **Ngữ nghĩa:** cùng chỉ tiêu, đơn vị, thời gian, dấu và mức chi tiết có cho cùng kết quả không.
- **Quyền:** cùng loại người dùng có phạm vi kết quả và thao tác như kỳ vọng không.

“App mới có nhiều chức năng hơn” không phải bằng chứng rằng mọi biến thể, cấu hình và đường điều hướng cũ đã được thay thế đúng trong hệ thống của khách hàng.

## 4. Từ thông tin chuẩn đến điều kiện thực tế

### 4.1. Tách bốn loại bằng chứng

Dùng bốn nhóm nhãn đơn giản để tránh coi một phần việc đã xong là cả đề xuất đã đạt:

| Nhãn trong hồ sơ dự án | Bằng chứng tối thiểu | Chưa được kết luận |
|---|---|---|
| Có bằng chứng sản phẩm | App/tài liệu đúng đích xác nhận phạm vi cần dùng | Hệ thống đã cài/cấu hình đúng |
| Sẵn sàng kiểm thử | Điều kiện áp dụng đã được đội kỹ thuật kiểm tra | Kết quả nghiệp vụ đã đúng |
| Kiểm thử đạt | Ca thử có đầu vào, kết quả và bằng chứng khớp | Đã được chủ nghiệp vụ chấp nhận vận hành |
| Được chấp nhận trong phạm vi | Chủ thể đúng thẩm quyền duyệt kết quả và giới hạn | Dùng được cho mọi edition, công ty hoặc release sau này |

Nếu một điều kiện chưa biết, ghi rõ **chưa xác minh**, không đổi thành “không hỗ trợ”. Nếu tài liệu đúng đích loại trừ chức năng, lưu bằng chứng để kết luận không đáp ứng phần đó. Hai trạng thái này dẫn đến hành động khác nhau.

### 4.2. Những điều kiện cần giao đúng người kiểm tra

Từ Implementation Information hoặc tài liệu app tương ứng, nhóm kỹ thuật xác nhận những điều kiện thật sự áp dụng cho hệ thống: thành phần, nội dung ứng dụng, cấu hình và tích hợp liên quan. Không lấy danh sách điều kiện của một edition làm mẫu bắt buộc cho mọi edition. [Hướng dẫn SAP về thư viện](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/bc22e4fe3dcb4113bacb950962b5eb68.html?locale=en-US) là điểm bắt đầu để định vị thông tin triển khai.

Kết quả nên được ghi bằng điều kiện có thể kiểm tra, ví dụ:

| Mã điều kiện | Nội dung cần xác minh | Người xác nhận trong ví dụ | Kết quả được chấp nhận |
|---|---|---|---|
| PRE-01 | Định danh hệ thống/release đúng hồ sơ | Quản trị hệ thống | Có bản kiểm kê và thời điểm lấy |
| PRE-02 | Đáp ứng điều kiện app theo tài liệu đúng đích | Đội ứng dụng/kỹ thuật | Từng điều kiện có bằng chứng, hoặc khoảng trống rõ |
| PRE-03 | Người dùng được phép có nội dung truy cập cần thiết | Đội phân quyền | Ca mở và thao tác đúng, không dùng tài khoản admin làm đại diện |
| PRE-04 | Dữ liệu mẫu đã tồn tại, posted/đúng trạng thái theo hợp đồng | Chủ quy trình nguồn | Danh sách khóa và số kiểm soát được chấp nhận |
| PRE-05 | Có đích điều hướng cần thử | Đội ứng dụng và phân quyền | Mở được nguồn được phép, chặn được nguồn ngoài phạm vi |

Đây là trách nhiệm trong tình huống học tập, không phải tên các role SAP được giao sẵn. Dự án thực tế cần người xác nhận cụ thể và quyền thay đổi được phê duyệt.

### 4.3. Thấy tile, chạy app và thấy dữ liệu là ba việc khác nhau

Ở Public Edition, tài liệu [Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html) mô tả mô hình cấp và kiểm soát quyền cho business user, trong đó có business catalog. Với mỗi đích, phải xem đúng cơ chế quyền và restriction được áp dụng cho app đang xét; không cấp quyền rộng để “chữa” một lỗi chưa xác định.

Ma trận kiểm thử cần ghi riêng:

- Có được truy cập chức năng này không?
- Được xem công ty/đơn vị/dữ liệu nào?
- Có được mở chi tiết hoặc điều hướng sang ứng dụng nguồn không?
- Export, lưu biến thể hoặc thao tác bổ sung có nằm trong phạm vi được phép không?

Một số màn hình tổng hợp có phạm vi được phê duyệt khác với màn hình chi tiết. Khi đó, kết quả tổng đúng và bị chặn chi tiết có thể là thiết kế hợp lệ. Không mặc định rằng tổng hợp được xem thì tất cả chứng từ phải được mở.

### 4.4. Phân biệt embedded SAC với phương án SAC riêng

Tên “SAP Analytics Cloud” trong một app nhúng không tự chứng minh mọi tính năng của một tenant SAC độc lập đều có ở đó. Tài liệu [Stories của Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/22c3b9bd3f80442bbe1e2f7f8885f6e3.html?locale=en-US) mô tả phạm vi tích hợp nhúng cho dữ liệu Public Edition. Vì vậy, nếu yêu cầu thêm nhiều nguồn, nhập kế hoạch hay chức năng khác, cần bằng chứng riêng cho đúng cách triển khai; không suy ra từ việc một story đã mở được.

## 5. Quy trình xác minh từ yêu cầu đến biên bản

```mermaid
flowchart TD
    A["Chốt câu hỏi và chỉ tiêu nghiệp vụ"] --> B["Xác nhận edition, release và môi trường"]
    B --> C["Tìm đúng app và định danh chính thức"]
    C --> D["Chọn ngữ cảnh sản phẩm/release trong tài liệu"]
    D --> E["Kiểm tra lifecycle và điều kiện áp dụng"]
    E --> F{"Đủ bằng chứng để thử?"}
    F -->|"Chưa"| G["Ghi khoảng trống và người xử lý"]
    F -->|"Có"| H["Thử bằng tài khoản và bộ chứng từ mẫu"]
    H --> I["Đối chiếu số, quyền và điều hướng"]
    I --> J{"Đạt hợp đồng đã chốt?"}
    J -->|"Chưa"| G
    J -->|"Có"| K["Chấp nhận có phạm vi và lưu bằng chứng"]
    K --> L["Xác minh lại khi nâng cấp hoặc thay đổi"]
```

Không bỏ bước đối chiếu số chỉ vì app là sản phẩm chuẩn. Chỉ tiêu chuẩn có thể không trùng định nghĩa nội bộ, hoặc người dùng đang chọn bộ lọc, ngày và loại tiền khác với yêu cầu.

## 6. Sản phẩm mẫu: xác minh app xem công nợ hiện tại

### 6.1. Bối cảnh và giới hạn của ví dụ

Công ty giả định cần xem công nợ phải thu **hiện tại**, phân theo company code và khách hàng, rồi mở chứng từ được phép để xử lý thu nợ. Chưa có yêu cầu snapshot lịch sử, dữ liệu ngoài S/4HANA hoặc nhập kế hoạch.

Trong bộ dữ liệu học tập, bản kiểm kê SYS-01 ghi hệ TEST-P, client 100, SAP S/4HANA Cloud Private Edition, release 2023, FPS02. Đây là cấu hình giả định của tình huống, không phải thông tin một tenant đã được kiểm tra thật. SAP có tài liệu cho mức phát hành này trong [What's New in SAP S/4HANA and SAP S/4HANA Cloud Private Edition 2023 FPS02](https://help.sap.com/doc/b870b6ebcd2e4b5890f16f4b06827064/2023.002/en-US/WN_OP2023_FPS02_EN.pdf); việc mức phát hành tồn tại không chứng minh một ứng viên app cụ thể được cung cấp ở đó.

Hai ứng viên trong ví dụ gọi là **CAND-A** và **CAND-B**. Đây chỉ là nhãn hồ sơ học tập, **không phải App ID, query ID hoặc tên sản phẩm thật của SAP**. Trong một triển khai thật, phải thay nhãn bằng định danh tìm được trong thư viện/tài liệu, không bịa mã kỹ thuật.

Giả sử nhóm đã thu được các gói bằng chứng sau trong một phiên kiểm thử được cho phép:

| Gói | Nội dung bằng chứng giả định |
|---|---|
| SYS-01 | Bản kiểm kê ghi đúng edition/release/mức cập nhật và hệ TEST |
| DOC-A | CAND-A có bằng chứng ở một edition khác; chưa có kết quả tra đúng đích TEST |
| DOC-B | Định danh thật của ứng viên B đã được lưu; tài liệu đúng sản phẩm/release xác nhận chức năng xem số dư hiện tại cần thử |
| PRE-B | Đội kỹ thuật xác nhận điều kiện app áp dụng đã đủ ở TEST; danh mục điều kiện đính kèm |
| IAM-B | Đã chốt các quyền kỳ vọng cho bốn tài khoản mẫu, không dùng tên role giả định làm bằng chứng cấu hình thật |
| SRC-01 | Chủ nghiệp vụ xác nhận sáu dòng mẫu và cách tính dưới đây |

Kết luận ban đầu: **CAND-A chưa đủ bằng chứng cho TEST**, không phải kết luận ứng viên đó không tồn tại. CAND-B đủ điều kiện bước vào kiểm thử, chưa được coi là nghiệm thu xong.

### 6.2. Bộ số kiểm soát và giả định tính toán

Đơn vị là triệu VND. Các dòng được xác nhận thuộc phạm vi công nợ hiện tại tại cùng mốc kiểm thử; dấu dương tăng khoản phải thu, dấu âm giảm khoản phải thu. Không cộng lẫn đồng tiền hay dùng số trước/sau sự kiện khác nhau để đối chiếu.

| Khóa mẫu | Công ty | Khách hàng | Dạng phát sinh trong mẫu | Tác động số dư hiện tại |
|---|---|---|---|---:|
| A-01 | 1000 | KH-A | Hóa đơn | +120 |
| A-02 | 1000 | KH-A | Khoản giảm/bù trừ đã được phản ánh đúng trong bộ nguồn | −30 |
| A-03 | 1000 | KH-B | Hóa đơn | +50 |
| B-01 | 2000 | KH-C | Hóa đơn | +80 |
| B-02 | 2000 | KH-C | Khoản giảm/bù trừ đã được phản ánh đúng trong bộ nguồn | −20 |
| B-03 | 2000 | KH-D | Hóa đơn | +40 |
| **Tổng** | | | **6 dòng kiểm soát** | **240** |

Đây là tập kiểm soát đơn giản để thử nghĩa chỉ tiêu, không phải mô tả đầy đủ mọi cách lưu open item/clearing trong SAP. Khi thử một app cụ thể, đối chiếu theo hợp đồng và grain của app, rồi dùng khóa thật đầy đủ để đi đến nguồn. Không ép app phải hiển thị đúng sáu dòng nếu grain hiển thị là khách hàng; phải có cách giải thích số tổng về cùng phạm vi nguồn.

```text
Công ty 1000 = 120 - 30 + 50 = 140
Công ty 2000 = 80 - 20 + 40 = 100
Toàn phạm vi = 140 + 100 = 240
Theo khách hàng: KH-A = 90, KH-B = 50, KH-C = 60, KH-D = 40
```

### 6.3. Quyền kỳ vọng được chốt trước khi thử

| Tài khoản mẫu | Quyền báo cáo kỳ vọng | Quyền chi tiết kỳ vọng | Kết quả cần kiểm tra |
|---|---|---|---|
| U-1000 | Chỉ công ty 1000 | Chứng từ nguồn thuộc công ty 1000 theo nhiệm vụ | Tổng 140; không lộ công ty 2000 hoặc tổng 240 |
| U-2000 | Chỉ công ty 2000 | Chứng từ nguồn thuộc công ty 2000 theo nhiệm vụ | Tổng 100; không lộ công ty 1000 |
| U-ALL | Được xem cả hai công ty ở mức tổng đã duyệt | Chỉ công ty 1000 | Tổng 240; chi tiết nguồn công ty 2000 bị chặn |
| U-0 | Không được sử dụng báo cáo này | Không có quyền nguồn trong bài thử | Không được đọc kết quả hoặc tổng qua app/export/đường điều hướng |

Các tên tài khoản là ký hiệu học tập. Bảng là yêu cầu đã được giả định phê duyệt, không khẳng định đặt tên role như vậy sẽ tạo đúng hành vi SAP. Kỳ vọng phải được kiểm tra cả đường dùng thông thường và các cách truy cập liên quan được cho phép thử.

### 6.4. Biên bản đầu ra hoàn chỉnh

| Trường hồ sơ | Nội dung chốt trong ví dụ |
|---|---|
| Mã hồ sơ | VERIFY-AR-01, phiên bản 1 |
| Đích | TEST-P, client 100; SAP S/4HANA Cloud Private Edition 2023 FPS02 theo SYS-01; không suy sang production |
| Ứng viên chọn | CAND-B; định danh chính thức và tài liệu đúng đích nằm trong DOC-B |
| Phạm vi | Số dư hiện tại, công ty 1000/2000, VND; không hứa phục hồi bản chốt lịch sử |
| Điều kiện | PRE-B đủ cho TEST; IAM-B và SRC-01 đã được xác nhận |
| Mức chi tiết | Chứng minh từ tổng công ty đến tổng khách hàng, sau đó truy nguồn theo quyền |
| Kết quả số | U-1000=140, U-2000=100, U-ALL=240; từng khách hàng 90/50/60/40 |
| Kết quả quyền | U-0 không có kết quả; U-ALL không mở nguồn công ty 2000 |
| Giới hạn | Chưa kết luận cho production, release khác, lịch sử key-date hoặc tính năng planning |
| Người chấp nhận | Chủ chỉ tiêu duyệt số/nghĩa; phân quyền duyệt phạm vi; chủ ứng dụng duyệt vận hành |
| Trạng thái ví dụ | Chỉ chấp nhận khi các ca thử bên dưới có bằng chứng đạt; không ký thay ca chưa chạy |
| Điều kiện kiểm tra lại | Nâng cấp, thay app/successor, thay quyền, điều kiện dữ liệu hoặc hợp đồng chỉ tiêu |

Một bộ hồ sơ thực tế cần điền release, định danh và đường dẫn bằng chứng chính xác trước khi ký. Việc bài học mô tả cấu trúc không cho phép giữ trống các trường đó trong hồ sơ triển khai thật.

### 6.5. Các ca thử để ra quyết định

| Mã | Ca kiểm tra | Kết quả kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| T-01 | Đối chiếu đích trên SYS-01 và DOC-B | Cùng sản phẩm/release áp dụng | Ngữ cảnh tra cứu, bản kiểm kê, ngày kiểm tra |
| T-02 | U-1000 xem cùng chỉ tiêu/mốc dữ liệu | Tổng 140; KH-A = 90, KH-B = 50 | Bộ lọc và kết quả, số nguồn cùng phạm vi |
| T-03 | U-2000 xem cùng phạm vi | Tổng 100; KH-C = 60, KH-D = 40 | Kết quả theo công ty/khách hàng |
| T-04 | U-ALL xem số tổng rồi mở nguồn 2000 | Tổng 240 hợp lệ; mở nguồn 2000 bị chặn | Hai thao tác và kết quả riêng biệt |
| T-05 | U-0 thử sử dụng app và đường export được phép kiểm thử | Không đọc được dữ liệu hoặc tổng | Kết quả từ chối, không chỉ ảnh tile trống |
| T-06 | Giảm phải thu 1000 thêm 10 sau mốc gốc, làm mới đúng cách | Kết quả mới 1000=130, toàn phạm vi230 | Sự kiện đã commit, thời điểm truy vấn và hiển thị |
| T-07 | Kiểm tra biến thể lưu sẵn của U-1000 | Không âm thầm đổi loại tiền/ngày/phạm vi để ra số khác | Bộ lọc có hiệu lực, không chỉ tên biến thể |

T-06 không đặt một SLA chung cho SAP. Trước khi chạy phải chốt ngưỡng độ trễ theo nhu cầu và phương án được chọn. Một kết quả cũ từ trước sự kiện không đủ để quy nguồn sai; cũng không được lấy số mới 230 so với bộ kiểm soát 240 mà bỏ qua mốc thời gian.

### 6.6. Ba quyết định thiết kế và một nhánh ngoại lệ

1. **Khóa bằng chứng theo sản phẩm/release:** tránh lấy CAND-A ở edition khác làm cam kết cho TEST. Lợi ích là người duyệt biết phần nào chưa có bằng chứng và không yêu cầu đội kỹ thuật triển khai một giả định chưa được xác minh.
2. **Đối chiếu theo công ty và khách hàng:** tổng 240 vẫn có thể che kết quả sai công ty 1000=160, công ty 2000=80. Bảng phân bổ và chi tiết nguồn bắt được lỗi mà một KPI tổng bỏ sót.
3. **Tách quyền tổng hợp và quyền nguồn:** U-ALL xem 240 nhưng không được mở nguồn 2000 là chủ ý đã duyệt. Không chữa bằng quyền rộng, không đánh trượt một kết quả bị chặn đúng thiết kế.

**Ngoại lệ sau nâng cấp:** app đang chạy được thông báo có successor trong tài liệu release mục tiêu. Không đổi trạng thái VERIFY-AR-01 thành “không còn dùng được” chỉ dựa vào chữ deprecated; cũng không giữ “đã đạt” cho release mới. Tạo phiên bản hồ sơ mới, xác minh định danh successor, đối chiếu T-02 đến T-07, kiểm tra biến thể và điều hướng. Khi chưa đủ bằng chứng, giữ kết luận cũ cho đích cũ và ghi phương án chuyển đổi đang chờ kiểm chứng.

## 7. Xử lý bằng chứng mâu thuẫn hoặc không đầy đủ

| Tình huống | Cách diễn giải đúng | Việc tiếp theo |
|---|---|---|
| Tài liệu có app, TEST không thấy | Chưa xác định là thiếu quyền, cấu hình hay sai đích | So SYS/DOC, điều kiện triển khai và tài khoản đại diện |
| Admin mở được, U-1000 không mở được | Chỉ admin đã chứng minh truy cập, chưa đạt người dùng nghiệp vụ | Kiểm tra quyền đã duyệt, không cấp toàn quyền để thử cho xong |
| U-1000 có 140 nhưng thấy toàn tổng 240 | Số phạm vi đúng chưa bù được lỗi tiết lộ tổng | Chặn nghiệm thu quyền, kiểm tra app/export/model theo phạm vi |
| Thư viện không tìm thấy bằng tên Việt | Chưa đủ chứng cứ app không tồn tại | Dùng tên gốc, định danh, bộ lọc và tài liệu đúng sản phẩm |
| Tài liệu app và thông báo release khác nhau | Có thể đang so hai phạm vi hoặc thời điểm khác | Ghi cả nguồn/ngữ cảnh, kiểm tra lại release và vòng đời |
| Không có quyền đọc SAP Note cần thiết | Phần điều kiện liên quan chưa xác minh | Nhờ đầu mối có quyền hợp lệ cung cấp kết luận phù hợp; không đoán nội dung |
| App chạy, số ra khác nguồn | Chưa thể phân biệt sai công thức với lệch scope/time | Đối chiếu cùng chỉ tiêu, bộ lọc, trạng thái, tiền tệ, quyền và mốc dữ liệu |

Không sửa số ở giao diện để làm ca thử đạt. Mọi chênh lệch cần được giải thích bằng dữ kiện, hoặc giữ là lỗi/khoảng trống có người xử lý.

## 8. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tìm tên app rồi bỏ qua edition/release | Hứa chức năng hoặc điều kiện triển khai của hệ khác | Gắn SYS-01 với lựa chọn sản phẩm/release trong DOC, kiểm tra từng đích |
| Xem link `latest` là tài liệu của production | Kết luận dựa trên release khác với hệ đang chạy | Lưu phiên bản áp dụng, ngày tra cứu và đoạn điều kiện cần kiểm chứng |
| Dùng tên tile làm định danh duy nhất | Nhầm app chuẩn, app tùy biến hoặc phiên bản kế nhiệm | Ghi định danh chính thức, cấu hình đích và liên kết tài liệu tương ứng |
| Coi có tile là đã có quyền dữ liệu | Có thể bị từ chối hoặc đọc quá phạm vi | Thử chức năng, dữ liệu, nguồn và export riêng bằng tài khoản đại diện |
| Chỉ kiểm tra tổng 240 | Sai phân bổ 160/80 vẫn được chấp nhận | So 140/100 và 90/50/60/40, giữ bằng chứng nguồn cùng mốc |
| Coi successor là thay thế tự động không cần thử | Mất biến thể, đường điều hướng hoặc khác nghĩa bộ lọc | So chức năng/ngữ nghĩa/quyền, chạy lại bộ ca ở release mục tiêu |
| Đồng nhất embedded story với SAC độc lập | Cam kết nguồn dữ liệu hoặc planning không có bằng chứng | Tách phương án triển khai và xác minh tính năng theo phạm vi tương ứng |
| Bỏ qua lỗi bằng cách cho admin chạy nghiệm thu | Che việc người dùng thật không dùng được hoặc thấy quá nhiều | Thử bằng tài khoản đúng nhóm quyền; admin chỉ hỗ trợ chẩn đoán trong phạm vi |

## 9. Bài thực hành

### Bài 1. Lập hồ sơ bằng chứng trước khi cấu hình

Một nhóm chỉ có ảnh “Receivables Overview” từ hội thảo, không có App ID. Đích là TEST với edition/release đã có trong bản kiểm kê SYS-T. Một đường dẫn tài liệu mở ở `latest`; admin đang thấy tile trong production nhưng tài khoản kế toán TEST chưa thử.

Lập bảng tối thiểu sáu khoảng trống. Với mỗi dòng, ghi thông tin cần lấy, người xác nhận và bằng chứng đầu ra. Kết luận hiện tại được phép viết là gì? Không tự bịa App ID hoặc cam kết hỗ trợ.

### Bài 2. Nghiệm thu số và quyền

Bộ số kiểm soát cùng mốc: công ty A có +90,−20,+30; công ty B có +70,−10. U-A chỉ được đọc công ty A; U-AB được đọc tổng hai công ty nhưng chỉ có quyền nguồn A. Kết quả thử: U-A thấy 100 và thẻ “Toàn hệ thống 160”; U-AB thấy 160 nhưng mở được nguồn B.

Tính số đúng theo công ty và toàn phạm vi. Lập bảng pass/fail cho ít nhất bốn khẳng định, phân biệt kiểm tra số với kiểm tra quyền. Nêu bằng chứng cần kiểm tra thêm mà không đề nghị cấp quyền rộng.

### Bài 3. Chuyển sang ứng dụng kế nhiệm

Hồ sơ cũ đã đạt cho hệ TEST-R1. Thông báo đúng release R2 nói app cũ bị ngừng khuyến nghị và có successor; chưa có kết quả thử trên R2. Nhóm muốn đổi nhãn hồ sơ cũ thành R2 vì hai màn hình có cùng tên chỉ tiêu.

Để thiết kế ca thử độc lập, dùng bộ kiểm soát giả định tháng 11, VND: công ty A có ba dòng +90, −20, +30; công ty B có hai dòng +70, −10, mỗi dòng có khóa nguồn riêng đã xác nhận. U-A chỉ xem A; U-AB xem tổng và phân bổ theo công ty A+B nhưng chỉ được mở nguồn A; U-0 không có quyền báo cáo/export. Biến thể V-A đã được duyệt phải giữ công ty A, tháng 11 và VND. Các dữ kiện này là đầu vào kiểm thử dự kiến trên R2, không phải kết quả R2 đã đạt.

Viết quyết định phạm vi trong tối đa 120 từ, rồi chọn ít nhất năm ca hồi quy phải chạy. Mỗi ca phải có điều kiện đầu vào và một kết quả có thể kiểm tra; không kết luận thời điểm app cũ bị xóa nếu chưa có bằng chứng.

### Bài 4. Phân biệt sai ứng dụng với lệch mốc dữ liệu

Tại 08:00, nguồn được xác nhận có công ty A=140, B=100. Lúc 08:02, nghiệp vụ giảm A thêm 10 đã commit. App hiển thị A=130, B=100 lúc 08:03 nhưng biên bản tester dùng số nguồn 08:00 để báo chênh lệch −10. Chưa có log về lần truy vấn hoặc bộ lọc có hiệu lực. Người dùng yêu cầu cập nhật được thấy trong 90 giây từ commit sau thao tác làm mới đúng cách.

Viết lại kết luận chênh lệch và đề xuất tối thiểu bốn bằng chứng cần bổ sung. Tính ngưỡng thời điểm đáp ứng, nêu rõ dữ liệu nào cho phép kết luận đạt SLA và dữ liệu nào vẫn còn thiếu.

## 10. Câu hỏi tự kiểm tra

1. Vì sao “có app trong thư viện” không đủ để xác nhận nó dùng được trên production?
2. Một app chưa tìm thấy bằng tên tiếng Việt có chắc không tồn tại cho sản phẩm mục tiêu không? Cần làm gì trước khi kết luận?
3. U-ALL được xem tổng nhưng bị chặn chứng từ ngoài phạm vi chi tiết có luôn là lỗi không?
4. Vì sao số tổng đúng vẫn chưa đủ cho nghiệm thu một ứng dụng phân tích nhúng?
5. Một story nhúng mở được có chứng minh mọi khả năng SAC độc lập hoặc nhập kế hoạch đã sẵn sàng không?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Có thể lập bảng sau; người phụ trách thực tế phải được chỉ định cụ thể trong dự án.

| Khoảng trống | Người xác nhận | Bằng chứng cần có |
|---|---|---|
| Chưa biết app nào | Chủ ứng dụng/nghiệp vụ | Định danh chính thức, tên gốc và phạm vi chức năng |
| Chưa chọn tài liệu đúng đích | Chủ ứng dụng/quản trị | Sản phẩm/release tài liệu khớp SYS-T |
| Chưa biết điều kiện triển khai | Đội kỹ thuật | Danh sách điều kiện áp dụng và kết quả kiểm tra ở TEST |
| Tile production chưa gắn với đích TEST | Quản trị/chủ ứng dụng | Nhận diện cấu hình/app tại hai môi trường riêng |
| Chưa thử quyền kế toán | Đội phân quyền và người dùng đại diện | Kết quả truy cập, phạm vi dữ liệu và nguồn đúng yêu cầu |
| Chưa có nghĩa chỉ tiêu/bộ số | Chủ chỉ tiêu/chủ nguồn | Hợp đồng và bộ chứng từ/số kiểm soát cùng mốc |
| Chưa biết vòng đời | Chủ ứng dụng | Thông tin lifecycle đúng release và successor nếu áp dụng |

Kết luận hợp lệ: “Có ứng viên từ ảnh tham khảo; chưa đủ bằng chứng xác nhận dùng được ở TEST hoặc production”. Không được ghi “không hỗ trợ” hoặc “đã sẵn sàng”.

**Bài 2.** A=90−20+30=100; B=70−10=60; tổng 160.

| Khẳng định | Kết luận | Lý do |
|---|---|---|
| U-A có số công ty A 100 | Đạt phần tính số A | Khớp ba dòng cùng phạm vi |
| U-A đọc được tổng 160 | Không đạt quyền | Quyền chỉ cho A; tổng liên quan B không được lộ trong yêu cầu |
| U-AB xem tổng 160 | Đạt phần tổng hợp | Đã được phép tổng hai công ty |
| U-AB mở được nguồn B | Không đạt quyền nguồn | Bảng quyền chỉ cho chi tiết A |

Cần lưu vai trò/restriction được duyệt và kết quả từng đường app/export/điều hướng được phép thử, bộ lọc có hiệu lực và khóa nguồn. Không kết luận chữa lỗi bằng cách mở quyền cho U-A hoặc U-AB.

**Bài 3.** Quyết định mẫu: “Hồ sơ cũ chỉ giữ giá trị cho TEST-R1 và cấu hình đã thử. R2 chưa nghiệm thu. Mở hồ sơ mới gắn đúng successor và tài liệu R2; đối chiếu điều kiện triển khai, số liệu, quyền, biến thể và đường truy nguồn. Chưa suy thời điểm app cũ bị xóa từ thông báo ngừng khuyến nghị. Chỉ chấp nhận phạm vi R2 sau khi bằng chứng và chủ thể chịu trách nhiệm xác nhận.”

Năm ca dưới đây cần chạy trên R2 với successor đã xác minh, dùng cùng mốc dữ liệu của bộ kiểm soát. Mỗi hàng phải lưu kết quả thực tế và bằng chứng riêng; bảng này mới là kỳ vọng, không tái dùng ảnh R1 làm kết quả R2.

| Ca hồi quy | Đầu vào/điều kiện | Kết quả có thể kiểm tra |
|---|---|---|
| Nghĩa chỉ tiêu và phân bổ | U-AB, năm dòng đã xác nhận; tháng 11, VND | A = 100, B = 60, tổng = 160; giải thích được từ năm khóa nguồn, không chỉ tổng đúng |
| Phạm vi dữ liệu | U-A chạy cùng chỉ tiêu và mốc dữ liệu | Chỉ A = 100; không có dòng B hoặc thẻ tổng toàn phạm vi 160 |
| Quyền âm tính | U-0 thử mở successor và đường export được cho phép kiểm thử | Không nhận chi tiết hoặc tổng của bộ dữ liệu được bảo vệ; không coi tile ẩn là bằng chứng đủ |
| Biến thể đã lưu | U-A mở V-A trên R2 | Bộ lọc có hiệu lực vẫn là A, tháng 11, VND; kết quả 100; không âm thầm về kỳ hoặc loại tiền mặc định khác |
| Điều hướng đến nguồn | U-AB chọn một dòng A và thử truy nguồn B trong ca thử đã duyệt | Dòng A đến đúng khóa nguồn đã kiểm soát; đường vào chi tiết B bị chặn, dù quyền xem tổng B = 60 là hợp lệ |

**Bài 4.** Chênh lệch −10 chưa chứng minh lỗi: có thể đang so trạng thái sau sự kiện với nguồn trước sự kiện. Kỳ vọng sau giảm là A = 130, B = 100, tổng 230. Nếu commit 08:02:00, ngưỡng 90 giây là 08:03:30. Hiển thị 08:03:00 nằm trước ngưỡng nhưng chưa đủ chứng minh đo đúng điều kiện.

Cần bổ sung: thời điểm commit chính xác/khóa sự kiện; lần làm mới và lúc truy vấn; bộ lọc/nghĩa chỉ tiêu/phạm vi quyền; bằng chứng kết quả chứa tác động −10 và thời điểm nhìn thấy; nguồn cùng mốc để đối soát. Nếu các bằng chứng xác nhận sự kiện đã nằm trong kết quả 08:03:00 sau làm mới đúng cách, độ trễ 60 giây đạt ngưỡng. Chỉ có ảnh 130 mà không biết query, bộ lọc và sự kiện thì còn thiếu căn cứ kết luận SLA.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Thư viện là bằng chứng cho đối tượng và ngữ cảnh sản phẩm/release đã chọn. Production còn phải đáp ứng điều kiện thực tế, quyền và hợp đồng số liệu; kết quả của một release khác không tự chuyển sang đích này.
2. Không. Tên dịch có thể khác tên tra cứu hoặc bộ lọc đang sai. Dùng tên gốc/định danh đúng, chọn sản phẩm/release, kiểm tra tài liệu liên quan và ghi khoảng trống nếu vẫn chưa xác minh được.
3. Không. Đó có thể là ma trận quyền đã được phê duyệt. Phải so với yêu cầu quyền tổng hợp và quyền nguồn riêng, không tự mở rộng quyền để hai mức giống nhau.
4. Sai lệch giữa công ty/khách hàng có thể bù trừ nhau; số tổng cũng có thể được tạo từ sai trạng thái, tiền tệ hoặc mốc dữ liệu. Cần phân bổ, chi tiết kiểm soát, quyền và khả năng truy nguồn phù hợp.
5. Không. Phải xét đúng kiểu tích hợp và phạm vi tính năng đã được xác minh. Một màn hình đọc dữ liệu không chứng minh đường nhập, quyền sửa, phiên bản hoặc quy trình kế hoạch đã có.

</details>

## 12. Checklist nghiệm thu hồ sơ ứng dụng

- [ ] Đã lưu edition, release và mức cập nhật phù hợp với sản phẩm, không chỉ ghi “S/4HANA”.
- [ ] Môi trường/client/tenant mục tiêu được phân biệt với hệ thống trong ảnh hoặc hướng dẫn.
- [ ] App có định danh chính thức đã xác minh, không dùng tên tile hoặc nhãn học tập làm App ID.
- [ ] Ngữ cảnh sản phẩm/release của tài liệu và thư viện khớp đích cần kết luận.
- [ ] Chức năng cần dùng được tách khỏi các chức năng chỉ suy đoán từ tên app.
- [ ] Các điều kiện triển khai áp dụng được kiểm tra, phần chưa biết có người xử lý.
- [ ] Vòng đời, successor và tác động nâng cấp đã được ghi theo bằng chứng đúng release.
- [ ] Bộ lọc, grain, trạng thái, tiền tệ và mốc dữ liệu có trong hợp đồng số kiểm soát.
- [ ] Đã đối chiếu số tổng cùng phân bổ và dữ kiện nguồn, không chỉ nhìn một KPI.
- [ ] Đã thử người dùng được phép, không được phép, tổng hợp và điều hướng nguồn theo ma trận đã duyệt.
- [ ] Kết luận có giới hạn rõ về môi trường, release, tính năng và những ca chưa chạy.
- [ ] Có người chấp nhận đúng phần trách nhiệm và điều kiện kiểm tra lại khi thay đổi.

## 13. Ghi nhớ

Chọn ứng dụng chuẩn là một giả thuyết triển khai cần bằng chứng, không phải cam kết tự động từ tên SAP. Một hồ sơ tốt nối được **đúng đích hệ thống → đúng ứng dụng → điều kiện thực tế → người dùng đúng quyền → số liệu đúng nghĩa → kết luận có phạm vi**. Nếu một mắt xích chưa xác minh, giữ nó hiển thị như khoảng trống thay vì che bằng ảnh màn hình hoặc quyền admin.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức để kiểm tra cách tra cứu, vòng đời và phạm vi sản phẩm. Khi áp dụng, chọn phiên bản phù hợp với hệ thống; các nhãn CAND và số liệu trong bài là giả định học tập, không phải bằng chứng sản phẩm hoặc kết quả kiểm thử tenant thật.

1. [SAP Learning — Explaining Application Types](https://learning.sap.com/courses/learning-the-basics-of-sap-fiori/explaining-application-types_cbee34f0-8b7c-41b7-9be0-e8f7a733441b): cách tìm ứng dụng và đọc thông tin theo sản phẩm/release; dùng để kiểm tra phương pháp nhận diện, không suy khả năng của mọi app.
2. [SAP Help — SAP Fiori App Reference Library](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8308e6d301d54584a33cd04a9861bc52/bc22e4fe3dcb4113bacb950962b5eb68.html?locale=en-US): nguồn định vị thông tin phiên bản sản phẩm, thành phần và điều kiện triển khai ứng dụng.
3. [SAP Help — App Lifecycle, Replacement, and Deprecation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/5efa551420f24d738131134c8101168a.html): phân biệt ngừng khuyến nghị và ứng dụng kế nhiệm; kiểm tra lại trong ngữ cảnh release áp dụng.
4. [SAP Help — Authorization Model, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html): khái niệm cấp/kiểm soát quyền business user; không dùng thay cho kiểm tra quyền riêng của app/edition khác.
5. [SAP Help — Stories, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/22c3b9bd3f80442bbe1e2f7f8885f6e3.html?locale=en-US): phạm vi tích hợp embedded SAP Analytics Cloud story, giúp tránh đồng nhất với một phương án SAC độc lập.
6. [SAP Help — SAP S/4HANA Cloud Public Edition product page](https://help.sap.com/docs/r/product/SAP_S4HANA_CLOUD) và [SAP Help — SAP S/4HANA product page](https://help.sap.com/docs/r/p/SAP_S4HANA_ON-PREMISE): chọn đúng trang sản phẩm và tài liệu release như Product Assistance, Feature Scope và thông tin thay đổi trước khi xác minh app.
