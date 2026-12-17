# Kiểm tra đối tượng di chuyển và giới hạn hỗ trợ theo phiên bản nguồn và đích

## Mục tiêu và phạm vi

Trong SAP Functional, chọn đúng đối tượng di chuyển không chỉ là tìm một tên gần giống dữ liệu nguồn. Người phụ trách phải chứng minh đối tượng đó dùng được cho **đúng sản phẩm, phiên bản, phương án di chuyển và biến thể nghiệp vụ**, rồi kiểm chứng dữ liệu sau tải.

Sau bài này, người học có thể:

- Lập hồ sơ cặp nguồn–đích và ma trận hỗ trợ cho từng nhóm dữ liệu.
- Đọc tài liệu đối tượng để tìm điều kiện tiên quyết, phần được hỗ trợ và phần bị loại trừ.
- Phân biệt lỗi không tương thích, lỗi thiếu điều kiện và lỗi ánh xạ nghiệp vụ.
- Thiết kế phép thử có tiêu chí chấp nhận theo khóa, chứng từ, số lượng và giá trị.
- Ra kết luận có bằng chứng, thay vì coi trạng thái tải thành công là phê duyệt vận hành.

Bài học sử dụng tình huống CT09 trong môi trường thử có thể đặt lại. Không thực hiện thao tác trên hệ thống SAP đang vận hành. Tên đối tượng trong bài là điểm bắt đầu tra cứu; không phải cam kết rằng mọi bản phát hành đều có cùng danh mục hoặc cùng cấu trúc.

## 1. Đối tượng di chuyển là gì?

**Migration object** mô tả cách một loại dữ liệu được đưa vào SAP đích, bao gồm cấu trúc, quan hệ và cách xử lý tương ứng. Không đồng nhất đối tượng này với một bảng cơ sở dữ liệu, một tệp nguồn hay một màn hình giao dịch.

Ví dụ, yêu cầu “di chuyển khách hàng” có thể chứa nhiều nhu cầu khác nhau:

| Nhu cầu thực tế | Câu hỏi phải giải quyết |
|---|---|
| Tạo dữ liệu chủ khách hàng | Những vai trò, cấp tổ chức và trường bắt buộc nào phải có ở đích? |
| Chuyển khoản phải thu còn mở | Dùng đối tượng khoản mở nào, với khách hàng và tài khoản nào đã tồn tại? |
| Giữ tham chiếu chứng từ cũ | Trường tham chiếu nào được hỗ trợ; có được giữ nguyên số chứng từ kế toán hay không? |
| Mang toàn bộ lịch sử giao dịch | Phạm vi công cụ có thực sự bao gồm lịch sử đó không? |
| Kiểm chứng thu tiền sau chuyển | Khoản mở có đúng khách hàng, hạn thanh toán và có thể xử lý theo nghiệp vụ không? |

SAP mô tả Migration Cockpit là công cụ đưa bộ dữ liệu ban đầu vào phục vụ vận hành. Trong tài liệu Public Edition, phạm vi gồm dữ liệu chủ, giao dịch còn mở và số dư, có cả số dư tài khoản lịch sử. Điều này **không đồng nghĩa** với chuyển toàn bộ chứng từ lịch sử của các quy trình đã đóng. Tài liệu cũng có hạn chế riêng cho đơn hàng có chứng từ kế tiếp. Khi làm dự án, phải đọc lại nhánh sản phẩm và phiên bản thực dùng. [SAP Help: What Data Can Be Migrated?](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/886e1b9bf25245d093a98e0c635818e5.html)

### Ba kết luận không được đánh đồng

1. **Có tên trong danh mục:** SAP có tài liệu cho một đối tượng trong nhánh đã chọn.
2. **Dùng được trong dự án:** cặp nguồn–đích, phương án, phạm vi kích hoạt và điều kiện đều phù hợp.
3. **Đạt nghiệm thu:** dữ liệu đã tải đúng và được kiểm chứng nghiệp vụ.

Kết luận thứ nhất không tự tạo ra hai kết luận còn lại.

## 2. Chốt phương án trước khi kiểm tra danh mục

CT09 có thể được dùng trong hai bài diễn tập độc lập:

- **Triển khai mới:** lựa chọn và kiểm tra đối tượng Migration Cockpit để nạp bộ dữ liệu ban đầu.
- **Chuyển đổi hệ thống:** đối chiếu dữ liệu trước và sau bằng công cụ, nhật ký và thủ tục của phương án chuyển đổi đã duyệt.

Không dùng Migration Cockpit để nạp lại cùng số dư và khoản mở vào hệ thống vừa chuyển đổi. Hai nhánh có thể dùng cùng bộ số để đối chiếu, nhưng không cộng kết quả tải của chúng vào cùng một hệ thống.

Đây là một ranh giới phương án, không phải khác biệt nhỏ về giao diện. SAP cũng tách New Implementation dùng Migration Cockpit và System Conversion thành các hướng chuyển đổi khác nhau trong tài liệu lựa chọn phương án. [SAP Help: Find Transformation Approach](https://help.sap.com/docs/btc/application-help/find-transformation-approach)

Với nhánh triển khai mới, tiếp tục xác định cách đưa dữ liệu vào cockpit:

| Phương án | Điều cần kiểm tra ở nguồn | Điều cần kiểm tra ở đích |
|---|---|---|
| Staging tables | Cách trích xuất, chuẩn hóa và bảo toàn khóa; khả năng đưa dữ liệu vào đúng cấu trúc | Đối tượng staging tương ứng, cấu trúc mẫu, trường bắt buộc, phụ thuộc và giới hạn nghiệp vụ |
| Direct transfer | Sản phẩm nguồn, phiên bản, thành phần kỹ thuật và kịch bản trích xuất được hỗ trợ | Kịch bản nguồn–đích, đối tượng thuộc đúng nhánh, kết nối và điều kiện tương thích |
| Chuyển đổi hệ thống | Hồ sơ kiểm tra và công cụ chuyển đổi đã duyệt | Đối chiếu sau chuyển đổi; không coi đây là một đợt nạp staging mới |

Trong tài liệu SAP S/4HANA 2025 FPS01, staging tables được cockpit tạo theo các đối tượng của dự án; có thể điền bằng template hoặc công cụ phù hợp. Vì vậy, “tải tệp” trong luồng này là cách điền staging tables, không nên mặc định đó là một phương án độc lập có cấu trúc giống các bản LTMC cũ. [SAP Help: Migrate Data Using Staging Tables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/87ffdbfebd504116b497c02d51ce5b58.html?locale=en-US)

## 3. Hồ sơ cặp nguồn–đích: tối thiểu phải biết gì?

Không ghi đơn giản “ECC sang S/4”. Một kết luận hỗ trợ cần gắn với một hồ sơ đủ cụ thể để người khác kiểm tra lại.

| Nhóm thông tin | Nội dung cần ghi | Vì sao ảnh hưởng đến quyết định |
|---|---|---|
| Phương án dự án | Triển khai mới hay chuyển đổi hệ thống | Tránh chọn nhầm công cụ và nạp trùng |
| Sản phẩm nguồn | Tên sản phẩm, thành phần liên quan, client/phạm vi dữ liệu | Xác định đúng kịch bản và dữ liệu được chọn |
| Phiên bản nguồn | Release, enhancement/support package và add-on liên quan | Cùng tên sản phẩm chưa đủ chứng minh tương thích |
| Sản phẩm đích | Public Edition, Private Edition hay SAP S/4HANA theo tài liệu áp dụng | Không dùng chéo tài liệu chỉ vì cùng có chữ S/4HANA |
| Phiên bản đích | Release, FPS/SPS hoặc mức cập nhật tương ứng | Danh mục và giới hạn đối tượng có thể thay đổi |
| Phương pháp | Staging tables hoặc direct transfer; kịch bản cụ thể | Cùng nghiệp vụ có thể dùng các đối tượng khác nhau |
| Cấu hình nghiệp vụ | Công ty, tiền tệ, ledger, tổ chức, phạm vi đã kích hoạt | Quyết định cấu trúc và giá trị hợp lệ |
| Mở rộng | Trường tùy chỉnh, điều chỉnh đối tượng, phiên bản mapping | Có trường ở màn hình không bảo đảm tải được |
| Dấu vết | Ngày tra cứu, phiên bản tài liệu, mã dự án, mã lượt thử | Biết kết luận áp dụng cho cấu hình nào |

Với direct transfer, ngoài mức phiên bản nền còn cần kiểm tra cặp nguồn–đích và thành phần kỹ thuật. Trang *Before You Start* của SAP S/4HANA hướng dẫn kiểm tra tương thích qua SAP Note 3209755 và xác định DMIS phù hợp qua hướng dẫn liên quan. Không suy luận “nguồn cao hơn mức tối thiểu thì mọi đối tượng đều được hỗ trợ”. Không xem phần mô tả công khai là thay thế cho nội dung Note áp dụng với hệ thống thực tế. [SAP Help: Before You Start](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/94f7b5a36db64633a4d49623f66e04c7.html)

**Lưu ý về CT09:** đề bài không cung cấp sản phẩm và mức phiên bản thực của nguồn, đích. Vì vậy, có thể lập danh sách ứng viên và tiêu chí kiểm tra, nhưng chưa được ký kết luận “được SAP hỗ trợ”. Đây là một kết luận hợp lệ về mức độ bằng chứng, không phải lý do tự chọn một phiên bản rồi gán cho CT09.

## 4. Đọc danh mục đối tượng theo đúng chiều

### Bước 1: Chọn đúng tài liệu sản phẩm và phiên bản

Trên SAP Help Portal, kiểm tra tên sản phẩm và bộ chọn phiên bản trước khi tìm tên đối tượng. Ghi lại phiên bản hiển thị trên trang; không chỉ lưu đường dẫn có chữ “latest”.

Ngày chốt số liệu của CT09 là một mốc nghiệp vụ, không tự xác định phiên bản phần mềm. Tương tự, tài liệu xuất hiện sau ngày chốt không chứng minh nội dung đó đã có trong môi trường diễn tập tại thời điểm chốt.

### Bước 2: Lọc theo migration approach

Cùng nội dung “khoản phải thu” có thể xuất hiện thành nhiều dòng. Danh mục SAP S/4HANA 2025 FPS01 phân biệt đối tượng staging và các biến thể direct transfer theo kịch bản; danh mục cũng cảnh báo đối tượng thực thấy trong hệ thống phụ thuộc phạm vi kích hoạt và phương án chọn. Dùng tên đầy đủ cùng phương án, không chỉ tên viết tắt nội bộ. [SAP Help: Available Migration Objects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/8dd142b479f9481891fa8b3f86648df3.html?locale=en-US)

### Bước 3: Mở trang chi tiết từng ứng viên

Danh mục chỉ giúp tìm đường. Trong trang chi tiết, lần lượt ghi:

- **Purpose / Business Object Definition:** đối tượng thực sự tạo hoặc chuyển cái gì?
- **Migration Approach / Scenario:** có đúng cách chuyển đang dùng không?
- **In Scope / Out of Scope / Restrictions:** biến thể dữ liệu nguồn có nằm ngoài phạm vi không?
- **Prerequisites / Predecessor Objects:** phải cấu hình hoặc tải gì trước?
- **Mapping Instructions:** quan hệ cha–con, khóa, kiểu dữ liệu và quy tắc ánh xạ.
- **Supported Features / Custom Fields:** hỗ trợ ở cấu trúc nào, không chỉ có hoặc không.
- **Post-Processing / Validation:** sau tải còn phải làm gì, kiểm tra ở đâu?

Một mục không đề cập đến yêu cầu của dự án không phải là bằng chứng rằng yêu cầu đó được hỗ trợ. Đánh dấu “cần làm rõ”, rồi tra tài liệu liên quan hoặc kênh hỗ trợ đã được dự án cho phép.

### Bước 4: Đối chiếu với dự án thử

Phân biệt:

- Tài liệu nói đối tượng tồn tại nhưng dự án không thấy đối tượng.
- Dự án có đối tượng nhưng thiếu cấu hình hoặc quyền sử dụng.
- Đối tượng tồn tại, chạy được nhưng không bao phủ biến thể dữ liệu nguồn.
- Đối tượng đúng phạm vi nhưng bảng ánh xạ của dự án sai.

Bốn tình huống cần các cách xử lý khác nhau. Không giải quyết tất cả bằng cách tải lại tệp.

## 5. Ví dụ đọc một giới hạn cụ thể

Tài liệu đối tượng **FI - Accounts receivable open item**, nhánh SAP S/4HANA 2023 Latest, mô tả phương án Staging Table. Trong phạm vi tài liệu đó, nhiều dòng khách hàng trên cùng một lần ghi chứng từ và số chứng từ kế toán bên ngoài nằm ngoài phạm vi hỗ trợ. Trang này cũng liệt kê dữ liệu tiền nhiệm như khách hàng và tài khoản G/L. Đây là ví dụ cho việc phải đọc chi tiết, không phải quy tắc áp đặt cho mọi đối tượng AR ở mọi phiên bản. [SAP Help: FI - Accounts receivable open item](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d3a3eb7caa1842858bf0372e17ad3909/c633ded541d44facae2a4938fd3c2e3c.html)

Từ ví dụ đó, người làm functional phải đặt các câu hỏi:

1. Nguồn đang có một hay nhiều dòng khách hàng trên chứng từ?
2. Nghiệp vụ cần giữ số chứng từ nội bộ cũ, hay chỉ cần tham chiếu truy vết?
3. Khóa nguồn có được giữ trong sổ theo dõi ngay cả khi số chứng từ đích khác?
4. Khách hàng có đúng vai trò và cấp công ty cần thiết chưa?
5. Tài khoản đối chiếu, ngày đến hạn và tiền tệ được xác nhận bằng báo cáo nào?

Nếu thiết kế nguồn không khớp giới hạn, không được tự chia chứng từ chỉ để làm tệp hợp lệ. Phải đánh giá tác động đến tham chiếu, thanh toán, đối chiếu và dấu vết kiểm toán, rồi duyệt phương án phù hợp. Việc nạp thành công sau khi sửa tệp chưa chứng minh rằng ý nghĩa chứng từ còn nguyên vẹn.

## 6. Ma trận hỗ trợ: một dòng cho một yêu cầu thực sự

Mỗi dòng phải gắn với một đối tượng, một phương án và một biến thể dữ liệu. Không dùng một dấu “đạt” chung cho toàn phân hệ FI hay MM.

### Mẫu ma trận

| Trường | Nội dung phải điền |
|---|---|
| Yêu cầu nghiệp vụ | Ví dụ: mang khoản phải thu AR-01 còn mở sang đúng khách hàng |
| Cặp nguồn–đích | Sản phẩm và mức phiên bản đã xác nhận |
| Đối tượng ứng viên | Tên đầy đủ, định danh nếu có, phương án và kịch bản |
| Bằng chứng SAP | Trang chi tiết, phiên bản tài liệu, giới hạn liên quan, Note cần kiểm tra |
| Bằng chứng môi trường | Đối tượng trong dự án thử, cấu trúc tải thực tế, cấu hình cần thiết |
| Phụ thuộc | Dữ liệu chủ và đối tượng tiền nhiệm |
| Kiểm chứng | Khóa, số lượng, giá trị, ngày, tổ chức, kết quả giao dịch mẫu |
| Kết luận | Chưa đủ bằng chứng / phù hợp để thử / bị chặn / đạt nghiệm thu |
| Trách nhiệm | Người thực hiện, người kiểm tra, ngày và mã lượt chạy |

Có thể dùng các trạng thái nội bộ sau; đây không phải tên trạng thái chuẩn của SAP:

- **CHƯA XÁC MINH:** thiếu phiên bản, tài liệu hoặc dữ liệu thực để kết luận.
- **PHÙ HỢP ĐỂ THỬ:** phạm vi tài liệu phù hợp, đã có kế hoạch kiểm chứng.
- **BỊ CHẶN:** có giới hạn hoặc điều kiện chưa giải quyết.
- **ĐẠT NGHIỆM THU:** đã có kết quả kỹ thuật và nghiệp vụ đáp ứng tiêu chí.

“Không tìm thấy đối tượng” chưa đủ để ghi “SAP không hỗ trợ”. Trước hết kiểm tra nhánh sản phẩm, phiên bản, phương án, bộ lọc, phạm vi kích hoạt và quyền. Ngược lại, nhìn thấy tên đối tượng cũng không đủ để ghi “đạt nghiệm thu”.

## 7. Áp dụng vào bộ dữ liệu CT09

### 7.1. Dữ liệu cần dùng

Công ty CT09 dùng VND, chốt nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Các giá trị tiền trong bảng dưới tính bằng **triệu đồng**.

| Khóa nguồn | Khóa đích đúng | Bản chất dữ liệu | Giá trị | Thuộc tính phải giữ |
|---|---|---|---:|---|
| AR-01 | BP-A | Khoản phải thu còn mở | 80 | Khách A-09, hạn 25/09/2026, quá hạn tại ngày chốt |
| AR-02 | BP-B | Khoản phải thu còn mở | 50 | Khách B-09, hạn 12/10/2026, chưa đến hạn |
| AP-01 | BP-C | Khoản phải trả còn mở | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Số dư tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản và giá trị chuyển giao | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Số dư tiền gửi | 40 | Đã đối chiếu sao kê |

Khóa PL1/K01/M01/L01 phải được đối chiếu với các trường tổ chức, vật tư và lô đã định nghĩa trong mô hình dữ liệu của bài thử. Không tự thay thứ tự thành phần hoặc suy rằng cả chuỗi là một trường SAP chuẩn.

Tương tự, BP-A, BP-B và BP-C là các khóa đích của tình huống. Khi chọn đối tượng, cần xác minh dữ liệu chủ khách hàng/nhà cung cấp và vai trò liên quan; không coi một mã BP có mặt là đủ cho mọi nghiệp vụ.

### 7.2. Danh sách ứng viên, chưa phải kết luận hỗ trợ

| Nhu cầu | Hướng kiểm tra đối tượng | Điều dễ chọn nhầm |
|---|---|---|
| AR-01 và AR-02 | Dữ liệu chủ khách hàng trước, sau đó khoản phải thu còn mở đúng phương án | Dùng một đối tượng khoản mở nhưng bỏ mất khóa nguồn hoặc sai đối tác |
| AP-01 | Dữ liệu chủ nhà cung cấp và khoản phải trả còn mở | Nhầm trạng thái chưa thanh toán với chứng từ đã đóng |
| ST-01 | Dữ liệu chủ vật tư và số dư tồn kho theo cấp tổ chức/lô thực có | Chỉ chuyển 60 triệu mà bỏ 100 chiếc hoặc sai đơn vị tính |
| FA-01 | Phân biệt dữ liệu chủ tài sản với đối tượng có giá trị/số dư/giao dịch được hỗ trợ | Tạo TS-01 nhưng chưa mang giá trị; hoặc nạp hai lần |
| BK-01 | Phân biệt dữ liệu chủ ngân hàng/tài khoản với số dư kế toán | Có NH-01 nhưng không có số dư 40; hoặc nạp trùng qua hai đường |
| Sổ cái | Xác định phần số dư còn phải nạp sau các bút toán do đối tượng khác tạo | Nạp lại số dư tài khoản đối chiếu đã phát sinh từ khoản mở |

Đối với CO, SD và PP trong một dự án rộng hơn, tiếp tục áp dụng cùng cách kiểm tra cho đối tượng chi phí, đơn bán, đơn mua hoặc lệnh sản xuất. Trạng thái “còn mở” trong ngôn ngữ nghiệp vụ phải được so với định nghĩa và giới hạn của đối tượng cụ thể. Không đưa thêm dữ liệu giả vào CT09 để minh họa các phân hệ này.

### 7.3. Kiểm soát đơn vị và chống ghi nhận hai lần

Bảng cân đối thử của CT09 có:

- Bên Nợ: phải thu 130 + tồn kho 60 + nguyên giá tài sản 120 + tiền 40 = **350**.
- Bên Có: hao mòn lũy kế 30 + phải trả 70 + vốn 250 = **350**.

Giá trị còn lại của tài sản là 120 − 30 = **90**. Con số 90 không phải một số dư cần cộng thêm vào sổ cái sau khi đã ghi nhận nguyên giá và hao mòn. Nếu các khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

Việc tài khoản nào nhận bút toán và tài khoản chuyển tiếp nào được dùng phải theo thiết kế đã duyệt cùng tài liệu đối tượng thực chọn. Bảng cân đối thử ở đây là chuẩn đối chiếu cuối cùng, không phải chỉ thị ghi trực tiếp mọi số dư vào từng tài khoản.

Đặc biệt, số 80 trong bài là **80.000.000 VND**. Khi điền template, phải xác nhận đơn vị tiền của trường đích. Không tải giá trị “80” rồi coi đó là 80 triệu. Kiểm tra tương tự với số lượng 100 chiếc và đơn giá 600.000 đồng.

## 8. Thiết kế phép thử để phân biệt ba loại lỗi

### 8.1. Lỗi không tương thích hoặc ngoài phạm vi

Ví dụ: đối tượng chỉ có cho một phương án khác, hoặc biến thể nghiệp vụ nằm trong mục Out of Scope của phiên bản đã chọn.

Cách xử lý:

1. Dừng kết luận hỗ trợ cho yêu cầu đó.
2. Ghi rõ giới hạn và dữ liệu nào bị ảnh hưởng.
3. Xem xét phương án được hỗ trợ khác, thay đổi phạm vi có phê duyệt hoặc yêu cầu làm rõ.
4. Không ghi trực tiếp vào bảng ứng dụng để vượt giới hạn.

Đổi direct transfer sang staging tables không tự mở rộng phạm vi nghiệp vụ mà đối tượng đích cho phép.

### 8.2. Lỗi điều kiện tiên quyết

Trong **nhánh thử riêng** của CT09, bỏ một trường bắt buộc trong dữ liệu BP-B theo cấu trúc thực đã xác định.

Kỳ vọng cần kiểm chứng:

- BP-B bị từ chối hoặc chưa được tạo đủ điều kiện theo nhật ký thực tế.
- Luồng tải phải có cơ chế chặn hoặc xử lý phù hợp để AR-02 không bị đưa sang một khách hàng thay thế.
- Ghi nhận trạng thái từng đối tượng; không giả định toàn bộ lượt tải tự động quay lui.
- Bổ sung trường bị thiếu, kiểm tra dữ liệu chủ thành công rồi mới xử lý lại phần khoản mở phụ thuộc.

Không tự đặt tên một trường “bắt buộc chuẩn cho mọi hệ thống”. Tính bắt buộc phải đến từ template, cấu hình và tài liệu đúng phiên bản. Nhánh âm tính này tách khỏi kết quả R2 chuẩn.

### 8.3. Lỗi ánh xạ nghiệp vụ

Ở R1, bước chuẩn hóa làm A-09 và B-09 cùng thành khóa 09. Bảng sửa tay sau đó ghép:

- AR-01 → BP-B, thay vì BP-A.
- AR-02 → BP-A, thay vì BP-B.

Hệ thống vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Đây là ví dụ **dùng được đối tượng nhưng chuyển sai ý nghĩa nghiệp vụ**, không phải bằng chứng đối tượng SAP bị thiếu hỗ trợ.

Phép thử phải giữ khóa nguồn đủ phân biệt và kiểm tra quan hệ đối tác trên từng khoản. Không chỉ kiểm tra tổng giá trị.

## 9. Bài thực hành

### Đề bài

Chỉ thực hành trên giấy hoặc môi trường thử có thể đặt lại theo phạm vi được phép.

1. Lập hồ sơ nguồn–đích cho CT09. Với dữ kiện chưa có, đánh dấu thiếu bằng chứng; không tự điền phiên bản.
2. Lập sáu dòng yêu cầu tương ứng sáu khóa nguồn. Với mỗi dòng, ghi loại dữ liệu, ứng viên cần tra, dữ liệu tiền nhiệm và phép kiểm chứng.
3. Chọn một đối tượng ứng viên AR trong một phiên bản tài liệu cụ thể. Ghi tên đầy đủ, phương án và một giới hạn có thể ảnh hưởng đến dữ liệu nguồn. Không coi phiên bản tham chiếu là cấu hình của CT09.
4. Từ mô tả R1, lập báo cáo đích trừ nguồn theo BP-A và BP-B; nêu vì sao tổng phải thu không đủ phát hiện lỗi.
5. Đề xuất trình tự sửa và thử R2 sao cho không xuất hiện khoản mở trùng. Nêu bằng chứng phải giữ của R1.
6. Thiết kế kiểm tra thiếu trường bắt buộc của BP-B trong nhánh riêng, bao gồm thứ tự xử lý lại.
7. Trong bản sao sau R2 đúng, thử thu 20 triệu cho AR-01. Xác định số dư còn lại theo khách hàng và tiền gửi. Nêu cách tách phép thử khỏi ảnh chốt.

### Hồ sơ phải nộp

- Ma trận hỗ trợ có trạng thái và khoảng trống bằng chứng rõ ràng.
- Bảng truy vết khóa nguồn → đối tượng → khóa đích → chứng từ đích.
- Báo cáo đối chiếu R1 và R2 theo đối tác, chứng từ, hạn thanh toán, tài khoản, số lượng và giá trị phù hợp.
- Nhật ký từ chối dữ liệu BP-B và xác nhận xử lý phụ thuộc.
- Bản ghi phép thử thu tiền, ghi rõ đây là bản sao sau R2, không phải số dư chốt.
- Kết luận những gì đã được kiểm chứng và những gì chưa được phép phê duyệt.

## 10. Tự đối chiếu kết quả

### 10.1. Kết luận về hỗ trợ

Chưa có phiên bản nguồn–đích thì các dòng CT09 chưa thể mang kết luận hỗ trợ cuối cùng. Kết quả hợp lý là danh sách ứng viên cùng việc cần xác minh. Bài tập đạt không đòi hỏi người học bịa ra một cấu hình hoặc giả lập bằng chứng SAP đã xác nhận.

Đối tượng số dư không thay thế dữ liệu chủ, và dữ liệu chủ không thay thế số dư. Đối tượng khoản mở phải bảo toàn quan hệ với đúng đối tác, không chỉ chuyển đúng tổng tiền.

### 10.2. Kết quả R1

Quy ước chênh lệch là **đích trừ nguồn**:

| Đối tác | Chuẩn tại nguồn theo ánh xạ đúng | Thực tế R1 tại đích | Chênh lệch |
|---|---:|---:|---:|
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Khoản quá hạn 80 của AR-01 thuộc nhầm BP-B. BP-A lại mang khoản 50 chưa đến hạn của AR-02. Cân sổ cái và đủ hai khoản không khắc phục được sai lệch danh tính và hạn thanh toán.

Chuẩn chấp nhận của bài thử là không có lệch khóa, số lượng hay tiền trên **bất kỳ khoản mở nào**. Không bù trừ −30 và +30 để ký đạt.

### 10.3. Sửa và chạy R2

Trình tự hợp lý:

1. Giữ nguyên nhật ký R1, đánh dấu cả hai dòng sai và ghi nguyên nhân mất tính duy nhất của khóa.
2. Sửa quy tắc chuẩn hóa và ánh xạ để AR-01 → BP-A, AR-02 → BP-B.
3. Thực hiện thủ tục đặt lại hoặc đảo hợp lệ đã duyệt cho môi trường thử; kiểm tra trạng thái đích trước khi tải lại.
4. Chạy R2 từ cùng đầu vào, giữ đúng một dòng cho mỗi khóa nguồn.
5. Đối chiếu từng khoản rồi mới tổng hợp sổ cái và các phân hệ liên quan.

Không nạp chồng hai khoản mới để “sửa” hai khoản sai. Tạo dự án migration mới cũng không có nghĩa các bút toán đã phát sinh ở đích tự biến mất. Cơ chế thử lại, đặt lại và đảo phải được xác nhận cho đối tượng và môi trường thực dùng, không giả định mọi đối tượng có cùng chức năng.

### 10.4. Thử thu tiền trong bản sao sau R2

Sau khi thu 20 triệu cho AR-01:

| Chỉ tiêu | Trước thử | Sau thử |
|---|---:|---:|
| Phải thu BP-A | 80 | 60 |
| Phải thu BP-B | 50 | 50 |
| Tổng phải thu | 130 | 110 |
| Tiền gửi | 40 | 60 |

Tổng tài sản không tăng do phép thử này: phải thu giảm 20, tiền tăng 20. Chứng từ phải gắn đúng AR-01 và BP-A. Các số 60, 50 và 60 thuộc bản sao thử giao dịch, không thay cho số dư chuẩn lúc 20:00 ngày 30/09/2026.

## 11. Khi phiên bản hoặc nội dung đối tượng thay đổi

Một dự án migration cũ không tự trở thành dự án dùng nội dung mới chỉ vì hệ thống đã nâng cấp. Theo tài liệu lập kế hoạch SAP S/4HANA 2025 FPS01, đối tượng trong dự án là bản sao của nội dung mẫu; cập nhật mẫu không tự cập nhật các bản sao đó. SAP khuyến nghị tạo dự án mới khi nâng cấp sang release mới. [SAP Help: Planning Your Migration Projects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/d218debc32de4a0e801a6ec7900beab7.html)

Vì vậy, khi có thay đổi release, gói cập nhật, nội dung sửa lỗi hoặc mở rộng:

1. Ghi lại mốc thay đổi và phiên bản đối tượng thực trong dự án.
2. So sánh danh mục, cấu trúc, trường bắt buộc, mapping và giới hạn giữa hai mức.
3. Kiểm tra đối tượng bị thay thế hoặc ngừng khuyến nghị; không suy rằng template cũ vẫn dùng được.
4. Tạo hoặc điều chỉnh dự án theo hướng dẫn đúng sản phẩm; không làm mất nhật ký cũ.
5. Thử lại cả trường hợp đúng, trường hợp bị từ chối và phép đối chiếu liên phân hệ.
6. Chỉ giữ kết luận hỗ trợ cũ nếu bằng chứng chứng minh nó vẫn áp dụng.

Khi đổi template hoặc mapping, cần ghi phiên bản cùng mã lượt chạy. Nếu R1 dùng một cấu trúc, R2 dùng cấu trúc khác mà hồ sơ không ghi rõ, người kiểm tra sẽ không biết sai lệch đến từ dữ liệu, quy tắc ánh xạ hay thay đổi nội dung đối tượng.

Không sao chép một thao tác kỹ thuật của On-Premise sang Public Edition chỉ vì cả hai có cùng tên công cụ. Khả năng mở rộng và cách quản trị phải được kiểm tra ở đúng nhánh.

## 12. Điều kiện kết thúc kiểm tra và bàn giao

### Cổng kiểm tra cho từng đối tượng

- Đã xác nhận đúng sản phẩm, phiên bản, phương án và phạm vi dữ liệu.
- Có bằng chứng về giới hạn hỗ trợ và các điểm ngoài phạm vi.
- Dữ liệu tiền nhiệm đã đạt, không có đối tượng phụ thuộc bị xử lý bằng khóa thay thế.
- Mỗi khóa nguồn có kết quả đích truy vết được; không thiếu và không trùng.
- Khóa tổ chức, đối tác, tài khoản, số lượng, đơn vị, tiền tệ và ngày liên quan đúng.
- Đã kiểm tra tác động kế toán, tránh nạp hai lần giữa số dư và đối tượng tạo bút toán.
- Đã kiểm tra mẫu giao dịch tiếp theo trên bản sao thử, nếu thuộc kế hoạch.
- Có người thực hiện và người kiểm tra xác nhận.

### Cổng quyết định vận hành không chỉ là kiểm tra đối tượng

Trong CT09, dữ liệu đúng là điều kiện cần nhưng chưa đủ. Phê duyệt còn cần xác nhận phân quyền, kết nối, khả năng phục hồi và nhân sự trực. Trưởng tài chính ký đối chiếu công nợ và sổ cái; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; ban chỉ đạo ký quyết định cuối.

Ở nhánh R1 sai, mốc quyết định cuối là **22:45**. Phương án chỉ xác nhận R2 lúc **23:10** không đủ điều kiện chờ tiếp vì mất cửa sổ quay lui; không được dùng lý do “đối tượng đã tải được” để vượt quyết định hoãn của tình huống.

Đơn ngoại tuyến OFF-09 phát sinh lúc **21:55** không thuộc ảnh chốt 20:00. Sau khi mở giao dịch, phải theo dõi để nhập đúng một lần trên hệ thống được chọn. Không trộn OFF-09 hoặc phép thử thu tiền vào số liệu dùng đánh giá độ đúng của bộ chuyển giao ban đầu.

Hồ sơ bàn giao cần tách ba loại bằng chứng:

| Loại hồ sơ | Chứng minh điều gì |
|---|---|
| Nhật ký kỹ thuật | Đối tượng nào được chọn, bị từ chối, mô phỏng hoặc tải; lỗi và mã lượt chạy |
| Xác nhận nghiệp vụ | Dữ liệu đúng theo đối tác, chứng từ, tài khoản, lượng, giá trị và khả năng xử lý tiếp |
| Biên bản quyết định dự án | Ai quyết định tiếp tục, hoãn hoặc khôi phục, vào thời điểm nào và dựa trên bằng chứng nào |

## Ghi nhớ

**Đúng tên đối tượng chưa đủ; đúng tổng tiền cũng chưa đủ.** Chỉ chấp nhận một thiết kế di chuyển khi có bằng chứng phù hợp với đúng cặp nguồn–đích, đúng phương án, đúng biến thể nghiệp vụ và kết quả kiểm chứng theo từng khóa. Nếu bằng chứng còn thiếu, kết luận chính xác nhất là “chưa xác minh”, không phải “chắc sẽ tải được”.

