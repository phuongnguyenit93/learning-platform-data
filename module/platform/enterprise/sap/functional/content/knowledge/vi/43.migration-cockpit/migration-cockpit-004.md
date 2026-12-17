# Tạo dự án thử và lập thứ tự nạp đối tác, vật tư, số dư cùng chứng từ mở

## Mục tiêu và phạm vi

Bài thuộc chương **Di chuyển dữ liệu với Migration Cockpit** của SAP_FUNCTIONAL. Trọng tâm là lập một dự án nạp thử có thể kiểm chứng: chuẩn bị dữ liệu chủ trước dữ liệu phụ thuộc, giữ đúng danh tính chứng từ và giải thích được các bút toán liên phân hệ.

Sau bài này, người học có thể:

- Lập hồ sơ dự án thử, phạm vi đối tượng và điều kiện bắt đầu.
- Thiết kế thứ tự nạp dựa trên quan hệ phụ thuộc thực tế, thay vì chỉ xếp theo tên phân hệ.
- Phân biệt khoản công nợ mở, tồn kho, giá trị tài sản và số dư sổ cái để tránh ghi nhận hai lần.
- Phát hiện trường hợp tổng tiền đúng nhưng đối tác sai; thiết kế lượt sửa mà không nạp chồng.
- Lưu bằng chứng kỹ thuật và chuyển kết quả cho người kiểm tra nghiệp vụ.

**Phạm vi thao tác được mô tả:** triển khai mới SAP S/4HANA, sử dụng Migration Cockpit với staging tables trong hệ thống thử có thể đặt lại. Đây là hướng dẫn học tập, không phải yêu cầu thực hiện trên một hệ thống đang vận hành.

Migration Cockpit phục vụ dữ liệu ban đầu, gồm dữ liệu chủ, giao dịch còn mở và số dư cần cho vận hành. Không mặc định dùng nó để sao chép toàn bộ lịch sử. [SAP Help: What Data Can Be Migrated?](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/886e1b9bf25245d093a98e0c635818e5.html)

Tên ứng dụng, danh sách đối tượng và cách xử lý tài sản có thể khác giữa các phiên bản, Public Edition và Private Edition/on-premise. Trước khi dùng hướng dẫn, ghi rõ phiên bản đích và đọc tài liệu đối tượng đúng phiên bản. Các nhãn tiếng Anh bên dưới là điểm nhận diện, không phải chuỗi nút bắt buộc giống nhau trên mọi hệ thống.

> Với phương án chuyển đổi hệ thống hiện hữu, dùng công cụ và nhật ký của phương án chuyển đổi. Không nạp lại bộ số dư qua Migration Cockpit vào chính hệ thống vừa chuyển đổi. Bộ CT09 dùng chung làm chuẩn đối chiếu, nhưng hai phương án không phải hai lượt nạp nối tiếp.

## 1. Hiểu đúng dự án thử

Một **migration project** là phạm vi quản lý các đối tượng, ánh xạ, lần xử lý và thông báo trong Migration Cockpit. Nó không tự tạo ra một hệ thống cách ly và không tự khôi phục dữ liệu đã ghi sổ.

Cần phân biệt ba lớp:

| Lớp | Nội dung phải kiểm soát | Ví dụ |
|---|---|---|
| Môi trường đích | Hệ thống/client thử, phân quyền, bản phục hồi, kết nối | Có thể đặt lại dữ liệu CT09 trước lượt R2 |
| Dự án Migration Cockpit | Phương án nạp, đối tượng, staging, ánh xạ | Dự án thử cho bộ chốt 30/09/2026 |
| Lượt chạy | Đầu vào, phiên bản ánh xạ, thời điểm, kết quả | R1 và R2 là hai lượt có nhật ký riêng |

Tạo dự án mới không đồng nghĩa xóa kết quả của dự án cũ khỏi sổ nghiệp vụ. Xóa tệp đầu vào hoặc đổi tên dự án cũng không đảo được chứng từ đã tạo.

Đối với các lần thử chuyển dữ liệu, SAP hướng dẫn tạo dự án thử mới và đưa các sửa đổi của lần trước vào lần sau. Việc tạo dự án mới vẫn phải đi cùng kế hoạch xử lý dữ liệu đích đã tồn tại. [SAP Help: Creating Migration Projects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/8365d5d936b9443da01194b760a54165.html)

## 2. Hồ sơ cần có trước khi tạo dự án

Không bắt đầu bằng việc tải một mẫu bảng tính rồi điền tiền vào đó. Trước hết, lập hồ sơ sau:

| Nội dung | Yêu cầu tối thiểu |
|---|---|
| Nhận dạng môi trường | Hệ thống/client thử, phiên bản SAP, company code CT09, tiền tệ VND |
| Điểm chốt | 20:00 ngày 30/09/2026, giờ Việt Nam; nguồn không đổi trong phạm vi ảnh chốt |
| Phạm vi | Dữ liệu chủ cần thiết, hai khoản AR, một khoản AP, tồn kho, tài sản, tiền gửi và phần sổ cái liên quan |
| Cách nạp | Staging tables; cách điền bảng staging được cho phép ở phiên bản đang dùng |
| Điều kiện kỹ thuật | Quyền ứng dụng, quyền chạy tác vụ, kết nối staging nếu dùng, dung lượng và khả năng xem nhật ký |
| Điều kiện nghiệp vụ | Tổ chức, kỳ hạch toán, tài khoản, xác định tài khoản, đơn vị tính và quy tắc đánh số đã sẵn sàng |
| Kiểm soát thử lại | Bản phục hồi hoặc thủ tục đặt lại/đảo hợp lệ; người có quyền thực hiện và người xác nhận |
| Tiêu chí đạt | Đúng khóa, số lượng, tiền và hạn thanh toán; đối chiếu sổ phụ với sổ cái; không có khoản mở trùng |
| Trách nhiệm | Người chuẩn bị, người chạy, người kiểm tra độc lập, người ký nghiệp vụ |

Với dữ liệu tài sản, phải xác định ngày chuyển giao, vùng khấu hao và phương thức nạp được hỗ trợ. Với tiền gửi, xác định tài khoản sổ cái nào nhận số dư và dữ liệu ngân hàng nào chỉ là dữ liệu chủ. Không giả định rằng mọi hệ thống đều có một đối tượng riêng mang tên “nạp số dư ngân hàng”.

Dữ liệu CT09 trong bài là **bộ kiểm soát**, chưa phải tệp nhập hoàn chỉnh. Các trường kỹ thuật như ngày chứng từ, loại chứng từ, tài khoản cụ thể hoặc trường bắt buộc của đối tác phải lấy từ thiết kế đã được phê duyệt và mẫu đúng phiên bản. Không tự bịa để vượt kiểm tra.

## 3. Tạo dự án thử theo phương án staging

### Bước 1: Xác nhận đích trước khi mở ứng dụng

Kiểm tra rõ đây là môi trường thử được phép đặt lại. Ghi hệ thống/client vào hồ sơ lượt chạy. Nếu chưa xác nhận được bản phục hồi và cách xử lý chứng từ đã ghi, chưa bắt đầu nạp.

### Bước 2: Tạo dự án có tên phân biệt được

Mở ứng dụng **Migrate Your Data - Migration Cockpit** hoặc tên tương ứng ở phiên bản đích. Chọn tạo dự án và phương án sử dụng staging tables. Tên gợi ý nội bộ:

```text
CT09_TEST_20260930_R1
Ảnh nguồn: 30/09/2026 20:00 Asia/Ho_Chi_Minh
Mục đích: nạp thử triển khai mới, không phục vụ vận hành
```

Tên trên là quy ước quản lý của bài, không phải mã chuẩn do SAP quy định. Lưu mã dự án thực tế mà hệ thống cấp.

### Bước 3: Chọn nơi lưu staging

Nếu phiên bản hỗ trợ nạp tệp vào staging trong cơ sở dữ liệu cục bộ, chọn tùy chọn tương ứng. Nếu dùng schema SAP HANA từ xa, chỉ chọn kết nối đã được quản trị viên cấu hình và cấp quyền. Không thay đổi kiến trúc hoặc tạo kết nối mới chỉ để làm bài.

SAP mô tả việc hệ thống tạo các bảng staging theo các migration object được chọn trong dự án. Vì vậy, tên và cấu trúc bảng không nên được tự suy đoán hoặc dùng lại tùy tiện từ dự án khác. [SAP Help: Migrate Data Using Staging Tables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/87ffdbfebd504116b497c02d51ce5b58.html?locale=en-US)

### Bước 4: Chọn đối tượng theo phạm vi, không chọn mọi đối tượng

Lập bảng “nhu cầu nghiệp vụ → migration object thực tế”:

- Khách hàng/nhà cung cấp: chọn đối tượng và phạm vi vai trò phù hợp để có BP, dữ liệu customer/supplier và company code cần dùng.
- Vật tư: chọn đối tượng Product/Material phù hợp với phiên bản.
- Công nợ: các đối tượng khoản mở phải thu và phải trả.
- Kho: đối tượng tồn kho ban đầu, sau dữ liệu chủ vật tư.
- Tài sản: đối tượng gộp hoặc tách dữ liệu chủ/giá trị theo phương án phiên bản hỗ trợ.
- Sổ cái: đối tượng số dư/khoản mở G/L thích hợp cho phần còn lại và xử lý tài khoản trung gian theo thiết kế.

Không coi tên “Business Partner” là bảo đảm đã có đủ vai trò tài chính. Một BP tồn tại nhưng thiếu dữ liệu customer ở CT09 vẫn chưa đủ để nạp khoản phải thu.

### Bước 5: Đọc quan hệ phụ thuộc và tài liệu trường

Xem **Predecessor Object** của từng đối tượng. Phân biệt:

1. Phụ thuộc bắt buộc do đối tượng SAP quy định.
2. Phụ thuộc phát sinh từ dữ liệu cụ thể, chẳng hạn lô hoặc tồn đặc biệt.
3. Điều kiện cấu hình và dữ liệu chủ đã có sẵn ở đích.

Danh sách đối tượng thực tế phụ thuộc phạm vi kích hoạt và phương án nạp; không thể dùng một danh sách tên đối tượng cố định cho mọi hệ thống. Ví dụ, Product là tiền nhiệm bắt buộc của đối tượng Material inventory balance trong tài liệu staging được tham chiếu. [SAP Help: Available Migration Objects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/8dd142b479f9481891fa8b3f86648df3.html?locale=en-US)

Nếu phiên bản có **Sequence Information**, dùng nó để hỗ trợ phân nhóm. Các nhóm phụ thuộc riêng của dự án vẫn cần được phân tích theo nghiệp vụ, không giao hoàn toàn cho số thứ tự trên màn hình. [SAP: What's New 2025, Sequence Information View](https://help.sap.com/doc/b870b6ebcd2e4b5890f16f4b06827064/2025.000/en-US/WN_OP2025_EN.pdf#page=32)

### Bước 6: Lấy mẫu và đóng băng phiên bản đầu vào

Tải mẫu từ đúng đối tượng của đúng dự án; đọc phần hướng dẫn và trường bắt buộc. Giữ nguyên cấu trúc kỹ thuật mà mẫu yêu cầu. Lưu riêng:

- Khóa nguồn đầy đủ, khóa đích và vai trò tổ chức.
- Phiên bản quy tắc chuẩn hóa và bảng ánh xạ.
- Mã tệp, số bản ghi nghiệp vụ dự kiến, đơn vị tiền và tổng kiểm soát.
- Người phê duyệt ánh xạ, thời điểm phê duyệt.

Một trường tiền có giá trị “80” trong bảng kiểm soát triệu đồng phải được chuyển đúng thành **80.000.000 VND** nếu trường nhập yêu cầu giá trị VND. Không nhập 80 VND và không nhân thêm lần nữa tại một bước khác.

## 4. Lập thứ tự nạp theo các cổng kiểm tra

Thứ tự dưới đây là thiết kế thực hành cho CT09. Phải điều chỉnh theo tài liệu đối tượng đã chọn, đặc biệt với tài sản và các phụ thuộc tồn kho.

| Đợt | Công việc | Điều kiện mở cổng | Bằng chứng cho đợt tiếp theo |
|---|---|---|---|
| 0 | Hoàn tất tổ chức và cấu hình nền, tài khoản, xác định tài khoản, kỳ nạp | Môi trường thử và khả năng đặt lại được xác nhận | Danh sách cấu hình sẵn sàng, ảnh số dư nền |
| 1A | Dữ liệu chủ đối tác cho BP-A, BP-B, BP-C | Khóa nguồn không bị rút gọn gây va chạm; vai trò và company code hợp lệ | Đúng đối tác, đúng vai trò, đúng tài khoản đối chiếu |
| 1B | Dữ liệu chủ vật tư và phạm vi tổ chức của khóa kho | Đơn vị tính, định giá và các trường cần dùng được xác nhận | Vật tư sẵn sàng ở đúng phạm vi nạp tồn |
| 1C | Dữ liệu chủ tài sản và ngân hàng/tài khoản liên quan nếu cần | Phương án tài sản và đường ghi nhận tiền gửi được chốt | Khóa TS-01 và NH-01 được đối chiếu với thiết kế |
| 2A | Nạp khoản phải thu, phải trả | Các đối tác tương ứng đã đạt 1A | Đủ 2 AR và 1 AP, đúng người và thuộc tính chứng từ |
| 2B | Nạp số lượng và giá trị tồn kho | 1B đạt; các tiền nhiệm bổ sung nếu có đã sẵn sàng | Đúng khóa kho, 100 chiếc, giá trị 60 triệu |
| 2C | Nạp giá trị tài sản theo đối tượng được chọn | Dữ liệu chủ hoặc cấu trúc gộp của đối tượng hợp lệ | Nguyên giá 120, hao mòn 30, còn lại 90 triệu |
| 3 | Nạp phần G/L còn lại, tiền gửi nếu theo đường này và các khoản cân đối trung gian | Đã xác định các bút toán do 2A–2C tạo | Sổ cái khớp nguồn, tài khoản trung gian được đối chiếu |
| 4 | Đối chiếu, thử nghiệp vụ trên bản sao, bàn giao | Không còn sai lệch hoặc trùng bản ghi trong phạm vi | Báo cáo và xác nhận nghiệp vụ |

Các nhánh 1A–1C có thể chuẩn bị song song khi không có phụ thuộc chéo. Không được vì nhánh vật tư đã đạt mà cho nạp AR của một khách hàng còn lỗi.

Nếu đối tượng tài sản **gộp cả dữ liệu chủ và giá trị**, thực hiện theo cấu trúc gộp đó. Bảng trên chỉ tách các cổng logic, không yêu cầu tự tách một đối tượng SAP thành hai cơ chế nạp.

### Vì sao phần G/L cần kế hoạch riêng?

Nạp khoản mở AR/AP có thể tạo bút toán vào tài khoản đối chiếu thông qua customer/supplier. Các đối tượng tài chính có các dòng đối ứng qua tài khoản chuyển đổi. Phải đọc logic ghi sổ của từng đối tượng và cân đối các tài khoản trung gian, thay vì nạp lại mọi tài khoản theo bảng cân đối thử. [SAP Help: Posting Logic During Migration](https://help.sap.com/docs/DATAMIG_S4HANA/0a51c1b7a2e14c1ab54ff8115ff110a1/af8751b510ca4550aeb1ed503eafa50e.html)

Với bộ CT09, lập ma trận chống trùng trước khi điền tệp:

| Thành phần nguồn | Một đường ghi nhận được chọn | Điều không được làm |
|---|---|---|
| AR 130, AP 70 | Khoản mở tương ứng và bút toán do chúng tạo | Nạp thêm toàn bộ 130/70 vào tài khoản đối chiếu đã có số dư từ khoản mở |
| Tồn kho 60 | Đối tượng tồn kho và bút toán tích hợp theo thiết kế | Nhập thêm 60 vào tài khoản tồn kho đã được ghi nhận |
| Tài sản | Ghi nhận nguyên giá 120, hao mòn 30 qua phương án tài sản | Ghi thêm 90 giá trị còn lại như một tài khoản tài sản mới |
| Tiền gửi 40 | Một đường số dư được phê duyệt cho NH-01 | Nạp 40 ở cả hai đường ngân hàng và G/L |
| Vốn 250 và trung gian | Phần G/L còn lại theo bảng kế hoạch bút toán | Bỏ qua số dư trung gian vì tổng Nợ/Có tạm thời đã cân |

Các số tài khoản chuyển đổi phải lấy từ cấu hình dự án. Không sao chép số tài khoản ví dụ trong tài liệu SAP thành số tài khoản của CT09.

“Chứng từ mở” cũng cần phân loại: hóa đơn AR/AP chưa thanh toán thuộc công nợ; đơn mua/bán còn mở là đối tượng logistics khác. Bộ CT09 chưa cung cấp đơn mua hoặc bán còn mở để nạp. Không tự tạo thêm đơn nhằm làm cho phạm vi có vẻ đầy đủ hơn.

## 5. Vòng xử lý một đối tượng

Thực hiện cùng một vòng kiểm soát cho từng đối tượng trong thứ tự đã duyệt:

1. **Kiểm tra đầu vào:** định dạng khóa, trường bắt buộc, quan hệ đầu–dòng, đơn vị, tiền tệ, trùng khóa nguồn và tổng kiểm soát.
2. **Đưa vào staging:** theo đường nạp của dự án; ghi số bản ghi đã nhận và lỗi cấu trúc.
3. **Chuẩn bị/xử lý dữ liệu:** thực hiện bước mà phiên bản yêu cầu để cockpit nhận dữ liệu; không bỏ qua cảnh báo về cấu trúc hoặc phụ thuộc.
4. **Hoàn tất mapping tasks:** xác nhận ánh xạ mã và giá trị. Ánh xạ cấu hình trên cockpit không thay thế việc kiểm tra bảng chuyển khóa do dự án tự chuẩn hóa.
5. **Simulate:** lưu thông báo và kết quả. Mô phỏng thành công không chứng minh khách hàng được gán đúng về nghiệp vụ.
6. **Migrate trong môi trường thử:** chỉ thực hiện khi cổng trước đạt; lưu khóa chứng từ đích, trạng thái thành công/lỗi/xử lý một phần.
7. **Đối chiếu sau nạp:** kiểm tra đối tượng nghiệp vụ ở đích, không chỉ đếm dòng staging.
8. **Mở cổng phụ thuộc:** người kiểm tra xác nhận trước khi nạp dữ liệu con.

Migration object có thể có nhiều bảng và nhiều dòng kế toán. Vì vậy, “một khóa nguồn chỉ có một dòng” trong bộ kiểm soát nghĩa là **một bản ghi nghiệp vụ được di chuyển cho mỗi khóa nguồn**, không có nghĩa chứng từ FI chỉ được có một dòng hạch toán.

Mẫu nhật ký tối thiểu:

```text
Mã lượt | Mã dự án | Đối tượng | Phiên bản đầu vào | Phiên bản mapping
Khóa nguồn | Khóa đích dự kiến | Khóa đích thực tế | Chứng từ đích
Số bản ghi nguồn | Thành công | Bị từ chối | Xử lý một phần
Thông báo | Hành động sửa | Người chạy | Người kiểm tra | Thời điểm
```

Nếu có trạng thái xử lý một phần, kiểm tra thực thể và chứng từ nào đã được tạo trước khi thử lại. Không mặc định tất cả đều thất bại rồi tải lại toàn bộ.

## 6. Bài thực hành CT09

### Dữ kiện và đề bài

Công ty CT09 dùng VND. Chốt nguồn lúc **20:00 ngày 30/09/2026**, giờ Việt Nam. Đích là hệ thống thử có thể đặt lại. Bảng dưới tính bằng **triệu đồng**:

| Khóa nguồn | Khóa đích đúng | Nội dung phải giữ |
|---|---|---|
| AR-01 | BP-A | Phải thu 80; khách A-09; hạn 25/09/2026, đã quá hạn |
| AR-02 | BP-B | Phải thu 50; khách B-09; hạn 12/10/2026, chưa đến hạn |
| AP-01 | BP-C | Phải trả 70; chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho 60; 100 chiếc × 600.000 VND |
| FA-01 | TS-01 | Giá trị còn lại 90; nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi 40; đã đối chiếu sao kê |

Giữ đầy đủ bộ khóa kho **PL1/K01/M01/L01**. Khi đưa vào mẫu, đối chiếu ý nghĩa từng thành phần với thiết kế đích; không tự suy một thành phần là số lô hoặc loại tồn đặc biệt nếu chưa được xác nhận.

Bảng cân đối thử nguồn:

| Bên Nợ | Số tiền | Bên Có | Số tiền |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng** | **350** | **Tổng** | **350** |

Lượt R1 có lỗi chuẩn hóa: A-09 và B-09 đều bị rút thành “09”. Sau sửa tay, AR-01 bị ghép sang BP-B và AR-02 sang BP-A. Vẫn có hai khoản phải thu, tổng 130 và sổ cái cân.

Thực hiện thiết kế trên giấy hoặc trong hồ sơ mô phỏng:

1. Lập dự án thử với phạm vi đối tượng, các tiền nhiệm và cổng kiểm tra của từng đợt nạp.
2. Ghi bảng ánh xạ R1 và đánh dấu cả hai dòng sai. Tính chênh lệch theo quy ước **đích trừ nguồn** ở từng BP.
3. Đề xuất cách giữ nhật ký R1 và xử lý dữ liệu đã ghi trước R2. Nêu lý do chỉ tạo dự án mới chưa đủ.
4. Lập bảng ánh xạ R2; thiết kế kiểm tra khi chạy lại cùng bộ đầu vào để không phát sinh bản ghi nghiệp vụ thứ hai cho cùng khóa nguồn.
5. Trong **nhánh thử riêng**, bỏ một trường bắt buộc thực sự của BP-B theo mẫu đang dùng. Nêu dữ liệu con phải bị giữ lại và thứ tự tải lại sau khi sửa.
6. Lập ma trận đường ghi nhận từng số dư để không nhập trùng sổ phụ và G/L.
7. Trong **bản sao sau R2**, thiết kế thử thu 20 triệu cho AR-01 và chỉ rõ báo cáo nào thuộc ảnh chốt, báo cáo nào thuộc giao dịch thử.
8. Nêu bằng chứng đủ để chuyển cho tài chính, kho và vận hành kiểm tra. Không quyết định vận hành chỉ dựa vào trạng thái migration thành công.

Không chấp nhận lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài.

### Tự đối chiếu

#### A. Bắt đúng lỗi mà tổng tiền không phát hiện

| Đối tác | Nguồn đúng | Đích R1 thực tế | Đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Sai lệch nằm ở danh tính, không phải tổng tiền. R1 gán khoản quá hạn 80 cho BP-B, trong khi khoản đó thuộc BP-A. Báo cáo chỉ cộng theo company code hoặc tài khoản G/L sẽ bỏ sót lỗi.

Bảng sửa đúng:

```text
AR-01 | A-09 | BP-A | 80 triệu | hạn 25/09/2026
AR-02 | B-09 | BP-B | 50 triệu | hạn 12/10/2026
```

Giữ A-09 và B-09 làm khóa phân biệt. Có thể bổ sung hệ thống nguồn vào khóa nếu phạm vi nhiều nguồn yêu cầu. Kiểm tra va chạm khóa trước khi nạp dữ liệu chủ, không chờ đến khi đã ghi công nợ.

#### B. R2 phải bắt đầu từ trạng thái đích đã được kiểm soát

Quy trình đúng gồm:

1. Lưu nhật ký, tệp đầu vào và ánh xạ sai của R1; không sửa mất dấu vết.
2. Ghi quyết định và bằng chứng đặt lại môi trường thử hoặc đảo/xử lý hợp lệ các đối tượng đã nạp theo thủ tục được duyệt.
3. Xác nhận trạng thái nền trước R2, gồm cả dữ liệu chủ và chứng từ liên quan.
4. Phê duyệt ánh xạ sửa, tạo dự án thử phù hợp với quy trình phiên bản và chạy lại theo cổng phụ thuộc.
5. Đối chiếu khóa nguồn với chứng từ đích: AR-01 có đúng một bản ghi nghiệp vụ ở BP-A; AR-02 có đúng một ở BP-B.

Không xóa trực tiếp bảng SAP để “dọn” lượt lỗi. Không coi Migration Cockpit là công cụ tự bảo đảm chạy nhiều lần mà không tạo trùng. Cách thử lại phụ thuộc đối tượng, trạng thái thực tế và cơ chế được hỗ trợ.

Nếu bỏ qua xử lý R1 rồi nạp chồng hai khoản mới, có nguy cơ thành bốn khoản AR, tổng 260 triệu. Ngay cả khi cơ chế nào đó từ chối trùng, vẫn phải có bằng chứng từ chối và đối chiếu, không được dựa vào kỳ vọng.

#### C. Nhánh thiếu trường bắt buộc của BP-B

Dùng một bản thử độc lập, không trộn với số liệu R2 đã xác nhận:

- Ghi rõ trường bị bỏ và thông báo nhận được ở bước kiểm tra/mô phỏng/nạp tương ứng.
- BP-B chưa đạt thì giữ lại AR-02. Không thay AR-02 sang BP-A để vượt lỗi.
- Bổ sung trường, xử lý lại đối tượng đối tác theo cơ chế hỗ trợ.
- Xác minh BP-B có đúng vai trò và company code; sau đó mới cho AR-02 đi tiếp.
- Kiểm tra các bản ghi đã thành công, nếu có, trước khi tải lại để tránh tạo trùng.

Không suy từ một lỗi BP-B rằng BP-A hoặc vật tư bắt buộc phải thất bại. Tuy nhiên, cả lượt thử chỉ được kết luận đạt khi toàn bộ phạm vi yêu cầu đã được đối chiếu.

#### D. Đối chiếu số dư và thử giao dịch

Ở ảnh chốt sau R2, kỳ vọng:

- BP-A 80, BP-B 50, BP-C phải trả 70 triệu.
- Tồn kho đúng khóa, 100 chiếc, giá trị 60 triệu.
- TS-01 có nguyên giá 120, hao mòn 30, còn lại 90 triệu.
- NH-01 có 40 triệu.
- Bảng cân đối thử: Nợ 350, Có 350 triệu; tài khoản trung gian chuyển đổi được giải thích và xử lý theo kế hoạch.
- Các khóa chứng từ, hạn thanh toán và tài khoản đúng; không chỉ tổng số dư đúng.

Trong bản sao thử nghiệp vụ, thu **20 triệu** cho AR-01 làm phần còn phải thu gắn với AR-01 ở BP-A còn **60 triệu**, BP-B vẫn **50 triệu**, tiền gửi tăng **40 → 60 triệu**. Thiết kế cách xử lý thanh toán phù hợp để đọc được số còn phải thu; không mặc định mọi phương thức partial payment đều làm thay đổi trực tiếp số tiền trên dòng hóa đơn gốc.

Gắn mã giao dịch thử và lập báo cáo riêng. Không dùng số 60 của BP-A hoặc tiền gửi 60 làm kết quả đối chiếu với ảnh chốt 20:00. Nếu cần thử lại, quay về bản sao đã kiểm soát hoặc xử lý giao dịch thử theo thủ tục được duyệt.

## 7. Điều kiện bàn giao và giới hạn thời gian

Bộ hồ sơ kết quả cần nối được ba lớp bằng chứng:

| Lớp bằng chứng | Nội dung | Người xác nhận |
|---|---|---|
| Nhật ký kỹ thuật | Mã dự án/lượt, đối tượng, mapping, lỗi, chứng từ tạo, xử lý trước R2 | Người chạy và người kiểm tra |
| Xác nhận nghiệp vụ | Công nợ theo BP/chứng từ/hạn/tài khoản; kho theo lượng và giá trị; tài sản và tiền gửi | Trưởng tài chính, trưởng kho theo phạm vi |
| Biên bản quyết định | Khả năng phục hồi, thời gian, rủi ro và lựa chọn tiếp tục/hoãn | Trưởng vận hành cung cấp xác nhận; ban chỉ đạo quyết định cuối |

Một dự án thử hoàn thành không tự cho phép mở vận hành. Trong diễn tập CT09, lúc 22:10 ước tính sửa và chạy R2 mất 40 phút, kiểm chứng lại 20 phút, nên chỉ xác nhận được lúc 23:10. Hạn quyết định cuối là **22:45**, do khôi phục cần 45 phút, xác minh 15 phút và dự phòng 15 phút trước hạn phục vụ 00:00 ngày 01/10.

Vì chủ nghiệp vụ không ký R1 và cửa sổ dự phòng không đủ, quyết định ở nhánh này là **hoãn, bắt đầu khôi phục trước hoặc tại 22:45**, không chờ 23:10. Không ghép kết quả của một lần diễn tập độc lập hoàn tất trước 22:35 vào nhánh R1 này để đổi quyết định.

Đơn ngoại tuyến **OFF-09**, phát sinh 21:55, nằm ngoài ảnh chốt 20:00. Theo dõi riêng và nhập đúng một lần vào hệ thống được chọn sau khi mở giao dịch. Không đưa đơn đó vào tệp số dư chốt hoặc nhập cả ở nguồn lẫn đích.

## 8. Checklist hoàn thành bài

- [ ] Xác định đúng phương án triển khai mới, môi trường thử và khả năng đặt lại.
- [ ] Dự án có phiên bản SAP, phạm vi đối tượng, phương án staging và đầu vào được quản lý.
- [ ] Thứ tự nạp có tiền nhiệm và cổng kiểm tra, không chỉ có lịch chạy.
- [ ] BP có đúng vai trò; vật tư có đúng phạm vi tổ chức trước dữ liệu phụ thuộc.
- [ ] Khóa A-09/B-09 không bị gộp; AR-01/AR-02 thuộc đúng BP và đúng hạn.
- [ ] Khoản mở, kho, tài sản, tiền gửi và G/L không bị nạp hai lần.
- [ ] Giữ được nhật ký R1; có bằng chứng xử lý đích trước R2 và kiểm tra không trùng.
- [ ] Nhánh thiếu trường BP-B và bản sao thử thu tiền được tách khỏi ảnh chốt.
- [ ] Đối chiếu cả số lượng, khóa, tiền, chứng từ, hạn thanh toán và tài khoản.
- [ ] Báo cáo kết quả thử phân biệt với xác nhận nghiệp vụ và quyết định vận hành.

**Điểm cần nhớ:** thứ tự nạp tốt là một chuỗi điều kiện đã được kiểm chứng. Dữ liệu chủ đúng mở đường cho chứng từ đúng; chứng từ đúng mới tạo cơ sở để tin số dư tổng hợp.

