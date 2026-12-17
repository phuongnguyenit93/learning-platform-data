# So sánh số lượng tồn, giá trị và công nợ chi tiết với số kiểm soát tại giờ chốt

## 1. Mục tiêu và giới hạn kiểm chứng

Một lượt di chuyển dữ liệu chỉ có thể được nghiệm thu khi dữ liệu đích vừa **đủ đối tượng, đúng khóa nghiệp vụ, đúng số lượng và đúng giá trị**, vừa khớp với ảnh nguồn tại giờ chốt. Trạng thái xử lý thành công trong công cụ nạp không thay thế được đối chiếu nghiệp vụ. Tổng Nợ bằng tổng Có cũng không chứng minh rằng tiền đang nằm ở đúng khách hàng.

Trong phạm vi SAP Functional, bài học nối ba lớp bằng chứng:

- **Logistics:** lượng tồn theo khóa quản lý hàng và giá trị tồn tương ứng.
- **Sổ chi tiết:** từng khoản phải thu, phải trả theo đối tác, chứng từ, hạn thanh toán và tài khoản.
- **Sổ cái:** số dư tài khoản và quan hệ với các phân hệ.

SAP S/4HANA Migration Cockpit phục vụ nạp dữ liệu ban đầu, gồm dữ liệu chủ, khoản mở và các số dư cần cho vận hành. Đối chiếu sau nạp phải xét đúng phạm vi đối tượng đã chọn, không giả định rằng toàn bộ lịch sử giao dịch nguồn đã được chuyển. Xem [SAP Help: What Data Can Be Migrated?](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/886e1b9bf25245d093a98e0c635818e5.html).

Bài dùng tình huống **CD-09**, công ty **CT09**, tiền tệ **VND**, giờ Việt Nam, chốt nguồn lúc **20:00 ngày 30/09/2026**. Chỉ thực hành trên tệp đối chiếu hoặc môi trường thử có thể đặt lại, không thực hiện thao tác trên hệ thống SAP đang vận hành.

Cách kiểm soát số liệu có thể dùng cho cả triển khai mới và đối chiếu trước, sau chuyển đổi hệ thống. Tuy nhiên, đây là hai phương án có công cụ và nhật ký riêng. **Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi** để làm cho báo cáo khớp.

## 2. Định nghĩa số kiểm soát trước khi so sánh

### 2.1. Cùng thời điểm, cùng phạm vi, cùng cách biểu diễn

“Số kiểm soát” là tập dữ liệu nguồn đã được xác nhận, có điều kiện chọn và dấu thời gian rõ ràng. Một bảng tổng hợp không ghi bộ lọc chưa đủ làm chuẩn nghiệm thu.

Mỗi gói đối chiếu cần ghi:

| Thuộc tính | Nội dung cần chốt |
|---|---|
| Phạm vi tổ chức | CT09; các đơn vị logistics và vùng định giá thuộc phạm vi đã duyệt |
| Thời điểm nghiệp vụ | 20:00 ngày 30/09/2026, giờ Việt Nam |
| Thời điểm xuất báo cáo | Ghi riêng cho nguồn và đích; có thể khác nhau nhưng phải cùng trạng thái nghiệp vụ |
| Kỳ, ngày và trạng thái chứng từ | Tiêu chí bao gồm/loại trừ, khoản còn mở tại giờ chốt, chứng từ đã đảo hoặc đã thanh toán |
| Tiền tệ | VND; không trộn số theo tiền chứng từ với số theo tiền công ty |
| Đơn vị | Tiền trình bày bằng triệu đồng; lượng tồn bằng chiếc |
| Khóa và ánh xạ | Phiên bản bảng ánh xạ, khóa nguồn được bảo toàn và khóa đích kỳ vọng |
| Mã lượt | Tách R1, R2, nhánh thử lỗi và bản sao thử giao dịch |
| Bộ lọc báo cáo | Ledger, tài khoản, đối tác, loại tồn và các chiều khác khi áp dụng |

Ngày hạch toán không thể hiện đầy đủ ranh giới lúc 20:00 nếu giao dịch còn tiếp tục trong cùng ngày. Vì vậy phải có bằng chứng khóa giao dịch, dừng tác vụ/giao diện và ảnh dữ liệu nhất quán. Một báo cáo xuất lúc 23:00 có chứa phát sinh sau chốt không tự trở thành ảnh chốt chỉ vì chọn ngày 30/09.

Không tự loại bỏ khoản quá hạn, khoản bị chặn thanh toán hoặc nhóm đối tác ít dùng khỏi báo cáo đích. Nếu nguồn gồm các khoản đó mà đích không gồm, hai báo cáo khác phạm vi dù tiêu đề giống nhau.

### 2.2. Chuẩn hóa đơn vị và dấu

Trong bài:

```text
60 triệu đồng = 60.000.000 VND
600.000 VND/chiếc = 0,6 triệu đồng/chiếc
100 chiếc × 0,6 triệu đồng/chiếc = 60 triệu đồng
Chênh lệch = Đích − Nguồn
```

Giữ số đầy đủ khi tính, chỉ định dạng rút gọn khi trình bày. Không lấy số hiển thị đã làm tròn để kết luận một dòng khớp chính xác.

Có thể dùng hai cột Nợ/Có hoặc một cột có dấu, nhưng phải thống nhất. Nếu quy ước Nợ dương, Có âm thì phải thu là +130, phải trả là −70 trong bảng sổ cái. Khi trình bày công nợ theo độ lớn, bảng phải trả có thể ghi 70, nhưng phải có cột “loại khoản” và quy tắc chuyển dấu. Không cộng độ lớn của phải thu và phải trả rồi so với một số dư ròng.

## 3. Thiết kế các tầng đối chiếu

### 3.1. Đếm đúng loại đối tượng

Phân biệt bốn số:

1. Số khóa nghiệp vụ nguồn cần chuyển.
2. Số đối tượng bị từ chối hoặc chưa xử lý.
3. Số đối tượng thực sự có ở đích, tra được bằng liên kết nguồn–đích.
4. Số chứng từ hoặc dòng kỹ thuật được SAP tạo.

Một đối tượng nguồn có thể tạo nhiều dòng hạch toán. Vì vậy “sáu khóa nguồn” không có nghĩa SAP phải tạo đúng sáu chứng từ hoặc sáu dòng sổ cái. Tương tự, một dòng tồn kho chứa 100 chiếc vẫn chỉ là một dòng đối chiếu nghiệp vụ, không phải 100 bản ghi.

Đối với các khoản mở CD-09, phải có đúng một khoản nghiệp vụ cho mỗi khóa nguồn đã giao; các dòng hạch toán kỹ thuật đi kèm không được tính như khoản mở bổ sung.

### 3.2. Tồn kho: kiểm lượng và tiền độc lập

Đối chiếu lượng ở mức chi tiết đủ nhận biết hàng nằm sai nơi. Trong SAP, tùy phạm vi có thể cần vật tư, nhà máy, địa điểm lưu kho, lô, loại tồn và định danh tồn đặc biệt. Giá trị lại phải được kiểm ở mức định giá phù hợp với cấu hình và báo cáo. Không giả định rằng báo cáo tài chính luôn có thể tách giá trị theo mọi chiều chi tiết của lượng tồn.

Với từng khóa, kiểm:

- Có ở cả nguồn và đích hay chỉ ở một bên?
- Khóa đích có đúng bảng ánh xạ đã duyệt không?
- Đơn vị cơ sở và hệ số quy đổi có đúng không?
- Lượng có khớp không, kể cả trường hợp chuyển nhầm giữa các loại tồn?
- Giá trị có khớp không, và có liên hệ được với báo cáo định giá, tài khoản tồn kho không?
- Chênh lệch giá trị có đến từ giá chủ, đơn vị giá, cách định giá, làm tròn hoặc giao dịch ngoài phạm vi không?

Tài liệu SAP liệt kê các lựa chọn kiểm chứng tồn như MMBE, MB52 và MB5L. Chọn báo cáo và quyền truy cập theo phiên bản triển khai; không mặc định mọi ứng dụng đều có ở mọi hệ thống. Xem [SAP Help: Material inventory balance](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/476cf31fd1e046a0889bc3ef8da325c3.html).

Cũng theo tài liệu đối tượng này, cách định giá khi nạp có thể phụ thuộc dữ liệu giá và giá trị bên ngoài được cung cấp. Vì vậy lượng đúng không đủ để chứng minh tiền đúng. Nếu lượng là 100 nhưng giá trị khác 60 trong bài tập, phải điều tra, không sửa một bút toán sổ cái độc lập chỉ để làm tổng khớp. Dữ liệu định giá trong Product là điều kiện liên quan trước khi nạp tồn; xem [SAP Help: Product](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/289644d401a844878ce84670517dfa98.html).

### 3.3. Công nợ: đúng tổng chưa đủ

Khóa đối chiếu khoản mở nên giữ định danh dòng nguồn và liên kết tới chứng từ/dòng đích. Không dùng riêng mã đối tác làm khóa duy nhất vì một đối tác có thể có nhiều khoản.

Các trường tối thiểu cần kiểm:

| Nhóm | Nội dung kiểm |
|---|---|
| Nhận diện | Công ty, khóa nguồn, chứng từ/dòng đích, loại phải thu hoặc phải trả |
| Chủ thể | Khách hàng/nhà cung cấp nguồn và đối tác đích đúng theo ánh xạ |
| Tiền | Tiền tệ, số tiền còn mở, chiều Nợ/Có, số theo tiền công ty |
| Hạn và trạng thái | Hạn thanh toán, ngày cơ sở/điều khoản nếu có, trạng thái mở, quá hạn tại giờ chốt |
| Hạch toán | Tài khoản đối chiếu, chỉ báo khoản đặc biệt nếu thuộc phạm vi |
| Truy vết | Mã lượt nạp, trạng thái xử lý, thông báo lỗi và người kiểm tra |

Ngày chứng từ hoặc số chứng từ đích có thể được xử lý theo thiết kế di chuyển; không ép số đích bằng số nguồn nếu thiết kế không yêu cầu. Điều bắt buộc là truy ngược được đúng khoản nguồn, không thiếu, không trùng và không gắn sai đối tác.

Đối chiếu ít nhất ở ba mức:

1. **Theo từng khoản:** so từng khóa và từng trường bắt buộc.
2. **Theo đối tác, tài khoản và hạn:** tổng hợp khoản chi tiết để phát hiện hoán đổi, sai nhóm hoặc sai tuổi nợ.
3. **Với sổ cái:** tổng chi tiết khớp tài khoản đối chiếu tương ứng theo cùng công ty, tiền tệ và phạm vi.

Nếu doanh nghiệp có khoản đặc biệt, chênh lệch tiền tệ hoặc nhiều tài khoản đối chiếu, phải tách nhóm và giải thích cầu nối, không dùng một tổng duy nhất che đi các nhóm khác nhau.

## 4. Bộ số thực hành CD-09

### 4.1. Đề bài

Dùng bảng sau làm ảnh nguồn được chốt lúc 20:00 ngày 30/09/2026. Tiền trong bảng tính bằng **triệu đồng**.

| Khóa nguồn | Khóa đích kỳ vọng | Đối tượng | Giá trị | Chi tiết bắt buộc |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09/2026, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10/2026, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 VND/chiếc |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Khóa tồn kho tổ hợp phải giữ đúng **PL1/K01/M01/L01**. Bài không bổ sung từ điển ý nghĩa từng thành phần; không tự suy thêm loại tồn, lô hoặc chiều định giá từ hình thức tên mã. Khi thực hành trên hệ thống, đối chiếu từng thành phần theo từ điển và bảng ánh xạ của dự án.

Bảng cân đối thử nguồn:

| Nhóm số dư | Nợ | Có |
|---|---:|---:|
| Phải thu | 130 | 0 |
| Tồn kho | 60 | 0 |
| Nguyên giá tài sản | 120 | 0 |
| Tiền gửi | 40 | 0 |
| Hao mòn lũy kế | 0 | 30 |
| Phải trả | 0 | 70 |
| Vốn | 0 | 250 |
| **Tổng** | **350** | **350** |

Ở R1, bước chuẩn hóa đã rút hai mã A-09 và B-09 thành cùng khóa 09. Sau một lần sửa tay, AR-01 lại được ghép sang BP-B và AR-02 sang BP-A. Đích vẫn có hai khoản phải thu, tổng 130 và sổ cái cân.

Yêu cầu người học:

1. Lập các số kiểm soát về số khoản mở, lượng tồn, giá trị và bảng cân đối thử.
2. Đối chiếu R1 theo từng khoản, từng đối tác và nhóm quá hạn; xác định điều gì vẫn khớp nhưng không đủ điều kiện nghiệm thu.
3. Đề xuất bằng chứng và trình tự sửa để R2 không bị nạp chồng.
4. Tách ảnh chốt khỏi phát sinh sau chốt và giao dịch thử.

Đề không cho số tài khoản cụ thể, hạn thanh toán của AP-01 hoặc ngày chứng từ gốc. Trong môi trường thực, phải lấy các trường đó từ nguồn được phê duyệt trước khi ký đối chiếu chi tiết; không tự điền giá trị để bảng trông đầy đủ.

### 4.2. Mẫu bảng làm việc

```text
Run_ID | Source_Key | Expected_Target_Key | Actual_Target_Key
Source_Count | Target_Count | Source_Quantity | Target_Quantity | Unit
Source_Amount | Target_Amount | Currency | Delta
Source_Due_Date | Target_Due_Date | Source_Account | Target_Account
Finding | Evidence | Owner | Review_Status
```

Lượng không áp dụng cho một khoản công nợ thì ghi “không áp dụng”, không ghi 0 rồi hiểu nhầm là đã kiểm. Số chứng từ đích phải nằm trong bằng chứng chi tiết, không chỉ nằm trong ảnh chụp tổng hợp.

## 5. Quy trình đối chiếu có thể lặp lại

### Bước 1. Khóa ảnh nguồn và danh sách kiểm soát

Lưu bản trích xuất không sửa trực tiếp, điều kiện chọn, người xuất, thời điểm, số dòng và mã phiên bản hoặc dấu kiểm tệp. Lưu riêng bảng ánh xạ. Ảnh nguồn vẫn phải thể hiện A-09 và B-09 là hai mã khác nhau; không để quy tắc chuẩn hóa lỗi trở thành chuẩn đối chiếu.

Ghi nhận các tác vụ và giao diện đã dừng. Nếu phát hiện nguồn thay đổi sau lúc chốt, phải lập cầu nối phát sinh và xác định lại ảnh hợp lệ, không sửa âm thầm số kiểm soát.

### Bước 2. Thu dữ liệu đích ở cùng trạng thái nghiệp vụ

Lấy nhật ký đối tượng nạp, danh sách bị từ chối, liên kết khóa nguồn–đích, báo cáo tồn, báo cáo khoản mở và bảng cân đối thử. Kiểm tra bộ lọc đích trước khi so số.

Một đối tượng bị từ chối phải hiện trong danh sách ngoại lệ. Không chỉ đối chiếu các dòng thành công rồi kết luận 100% dữ liệu đã khớp. Một thông báo nạp thành công cũng chưa chứng minh đối tác và hạn thanh toán đúng.

### Bước 3. Kiểm tra trùng và ánh xạ trước khi cộng tiền

Thực hiện các phép kiểm độc lập:

- Khóa nguồn có duy nhất trong phạm vi đối tượng không?
- Có khóa nguồn nào mất khỏi danh sách đích không?
- Có khoản đích nào không truy được về danh sách nguồn được duyệt không?
- Một khóa nguồn có tạo nhiều khoản nghiệp vụ đích không?
- Bảng ánh xạ có ghép đúng từng nguồn sang khóa đích kỳ vọng không?

Nhiều mã nguồn cùng đi tới một đối tác đích có thể là thiết kế hợp lệ ở dự án khác, nhưng phải được phê duyệt và vẫn bảo toàn từng khoản. Trong CD-09, việc gộp A-09 và B-09 thành 09 là lỗi, không phải một phương án hợp nhất được duyệt.

### Bước 4. Đối chiếu chi tiết bằng phép ghép đầy đủ

Dùng khóa nguồn ổn định để ghép hai bên, sau khi kiểm tra trùng. Phép ghép phải giữ cả dòng chỉ có ở nguồn và dòng chỉ có ở đích. Nếu chỉ giữ những dòng có ở cả hai bên, khoản bị thiếu sẽ biến mất khỏi báo cáo chênh lệch.

Luồng xử lý dưới đây là giả mã cho tệp đối chiếu, không phải lệnh cập nhật SAP:

```text
kiểm_tra_trùng_khóa(nguồn)
kiểm_tra_nhiều_khoản_đích_cho_cùng_khóa_nguồn(đích)

kết_quả = ghép_đầy_đủ(nguồn, đích, theo_khóa_nguồn)

với từng dòng:
    nếu thiếu ở một bên: ghi ngoại lệ THIẾU hoặc THỪA
    nếu có cả hai:
        so khóa đích thực tế với khóa đích kỳ vọng
        so tiền tệ, dấu, số tiền, hạn thanh toán, tài khoản
        so lượng và đơn vị khi có
        tính chênh lệch tiền = tiền đích - tiền nguồn
        tính chênh lệch lượng = lượng đích - lượng nguồn
```

Không quy mọi trường thiếu thành 0 trước khi phân loại. “Không có khoản AR-02 ở đích” khác với “AR-02 có số dư 0 do đã được thanh toán”. Cả hai đều cần giải thích so với ảnh chốt nhưng nguyên nhân và cách xử lý khác nhau.

### Bước 5. Tổng hợp và nối sang sổ cái

Chỉ sau bước chi tiết mới cộng theo đối tác, hạn và tài khoản. Kiểm tra cả:

- Tổng chênh lệch có dấu.
- Tổng trị tuyệt đối của chênh lệch giữa các nhóm.
- Số dòng sai trường khóa, tài khoản hoặc hạn, kể cả khi chênh lệch tiền từng dòng bằng 0.
- Tổng chi tiết phân hệ so với tài khoản tương ứng trên sổ cái.

SAP mô tả việc nạp khoản mở AR/AP sẽ hạch toán gián tiếp vào tài khoản đối chiếu thông qua khách hàng/nhà cung cấp. Vì vậy không nhập thêm số dư tổng tương ứng nếu khoản mở đã tạo số dư đó. Xem [SAP Help: Posting Logic During Migration](https://help.sap.com/docs/DATAMIG_S4HANA/0a51c1b7a2e14c1ab54ff8115ff110a1/af8751b510ca4550aeb1ed503eafa50e.html).

Tương tự, phải ghi rõ đối tượng nào chịu trách nhiệm tạo số dư tồn kho, tài sản và tài khoản chuyển tiếp theo phương án nạp được duyệt. Không coi việc cùng một giá trị xuất hiện trong hai báo cáo là chỉ dẫn nhập giá trị đó hai lần.

### Bước 6. Giữ lỗi, sửa nguyên nhân và kiểm lại toàn bộ phạm vi

Giữ nhật ký R1 và đánh dấu hai dòng sai. Sửa quy tắc chuẩn hóa, bảng ánh xạ và có người thứ hai kiểm tra. Trước R2, dùng thủ tục đặt lại hoặc đảo hợp lệ đã được duyệt cho môi trường thử, rồi xác minh trạng thái nền. Không xóa trực tiếp dữ liệu SAP và không nạp thêm hai khoản mới lên trên các khoản sai.

Sau R2, chạy lại toàn bộ các kiểm tra khóa, lượng, tiền, hạn và tài khoản. Việc chạy lại cùng đầu vào phải cho đúng một khoản nghiệp vụ trên mỗi khóa nguồn, nhưng không được giả định rằng thao tác nạp lặp luôn tự chống trùng. Bằng chứng chống trùng nằm ở thiết kế thủ tục và kết quả đối chiếu.

Trong nhánh thử riêng có BP-B thiếu trường bắt buộc, ghi rõ BP-B bị từ chối và kiểm trạng thái các đối tượng phụ thuộc. Khắc phục dữ liệu chủ trước, xác nhận BP-B hợp lệ rồi mới xử lý lại khoản phụ thuộc chưa thành công theo thủ tục được duyệt. Không trộn kết quả nhánh lỗi này vào R2 đã nghiệm thu.

## 6. Tự đối chiếu kết quả CD-09

### 6.1. Các số phải khớp sau một lượt đúng

| Chỉ tiêu | Kỳ vọng tại giờ chốt |
|---|---|
| Khóa nghiệp vụ nguồn | 6 khóa: AR-01, AR-02, AP-01, ST-01, FA-01, BK-01 |
| Khoản phải thu | 2 khoản, tổng 130 |
| Phải thu BP-A | AR-01: 80, hạn 25/09/2026, quá hạn |
| Phải thu BP-B | AR-02: 50, hạn 12/10/2026, chưa đến hạn |
| Khoản phải trả | AP-01 tại BP-C: 1 khoản, giá trị 70, chưa thanh toán |
| Tồn kho ST-01 | Đúng khóa PL1/K01/M01/L01, 100 chiếc, giá trị 60 |
| Tài sản TS-01 | Nguyên giá 120, hao mòn 30, giá trị còn lại 90 |
| Tiền gửi NH-01 | 40 |
| Bảng cân đối thử | Nợ 350, Có 350 |

Không cộng các giá trị 80, 50, 70, 60, 90 và 40 thành một “tổng kiểm soát” dùng chung. Chúng trộn phải thu, phải trả và tài sản ròng nên không phải tổng Nợ hoặc tổng Có.

Giá trị còn lại 90 của FA-01 là **120 − 30**, không phải một khoản Nợ bổ sung. Nếu đã biểu diễn nguyên giá 120 và hao mòn Có 30 trên sổ cái thì không ghi thêm Nợ 90. Kiểm tra theo giá trị ròng cho kết quả tài sản 320 = phải trả 70 + vốn 250; đó là một cách trình bày khác với tổng hai bên bảng cân đối thử 350.

### 6.2. Vì sao R1 không đạt dù sổ cái cân?

Theo dữ kiện R1:

| Khóa nguồn | Đích đúng | Đích R1 | Tiền R1 | Hạn theo khoản nguồn | Kết luận |
|---|---|---|---:|---|---|
| AR-01 | BP-A | BP-B | 80 | 25/09/2026 | Sai đối tác, khoản quá hạn nằm ở BP-B |
| AR-02 | BP-B | BP-A | 50 | 12/10/2026 | Sai đối tác, khoản chưa đến hạn nằm ở BP-A |

Ở mức từng khóa nguồn, số tiền vẫn là 80 và 50 nên chênh lệch tiền có thể bằng 0. Nhưng phép kiểm khóa đích thất bại ở cả hai khoản.

Tổng hợp theo đối tác đúng cho thấy:

| Đối tác | Nguồn kỳ vọng | Đích R1 | Đích − Nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | −30 |
| BP-B | 50 | 80 | +30 |
| **Tổng** | **130** | **130** | **0** |

Tổng chênh lệch bằng 0 vì hai sai lệch bù nhau. Tổng trị tuyệt đối ở mức đối tác là 30 + 30 = **60**, không phải 60 triệu bị mất hoặc thừa trên toàn công ty. Nó là tín hiệu tiền đang nằm sai nhóm. Không dùng chỉ tiêu này một mình thay cho kiểm tra từng trường.

Tại giờ chốt, tổng phải thu quá hạn vẫn là **80** nếu hạn của từng khoản được giữ nguyên. Báo cáo tuổi nợ toàn công ty có thể vẫn khớp, trong khi chủ thể phải đòi nợ sai hoàn toàn:

- BP-A phải có 80 quá hạn, nhưng R1 không có khoản quá hạn đó tại BP-A.
- BP-B đáng lẽ chưa có khoản quá hạn trong bộ số này, nhưng R1 mang 80 quá hạn từ AR-01.

Do đó, R1 không được ký xác nhận công nợ. Không thể sửa bằng bút toán chuyển 30 giữa hai khách vì yêu cầu là trả lại **đúng từng khoản AR-01 và AR-02**, không chỉ khớp số dư ròng theo khách.

### 6.3. Kỳ vọng R2

Sau sửa ánh xạ và đặt lại/đảo hợp lệ:

- AR-01 chỉ xuất hiện một lần tại BP-A, tiền 80 và hạn 25/09/2026.
- AR-02 chỉ xuất hiện một lần tại BP-B, tiền 50 và hạn 12/10/2026.
- BP-A và BP-B đều có chênh lệch tiền bằng 0; không còn lỗi khóa.
- AP-01, ST-01, FA-01 và BK-01 vẫn giữ đúng số kiểm soát, không bị ảnh hưởng bởi việc sửa hai khoản phải thu.
- Không có khoản nạp chồng; bằng chứng tài khoản và chứng từ được kiểm lại.

Với bộ số thử này, yêu cầu là khớp chính xác. Không được hợp thức hóa lỗi khóa, số lượng hoặc tiền của khoản mở bằng một ngưỡng sai lệch. Nếu dự án thực tế có quy tắc làm tròn hợp lệ, phải quy định và phê duyệt riêng theo tiền tệ, đối tượng và nguyên nhân; điều đó không làm lỗi đổi khách hàng trở nên chấp nhận được.

## 7. Tách ảnh chốt khỏi phát sinh sau chốt

### 7.1. Khoản thu thử 20 triệu

Chỉ thử thu trên **bản sao sau R2**. Thu 20 cho AR-01 tạo kỳ vọng nghiệp vụ:

| Chỉ tiêu | Ảnh chốt R2 | Sau thu thử | Biến động |
|---|---:|---:|---:|
| Phải thu BP-A | 80 | 60 | −20 |
| Phải thu BP-B | 50 | 50 | 0 |
| Tổng phải thu | 130 | 110 | −20 |
| Tiền gửi NH-01 | 40 | 60 | +20 |

Đây là kết quả thử xử lý khoản thu, không phải chênh lệch di chuyển. Bảng cân đối vẫn có thể cân vì khoản giảm phải thu được bù bằng tăng tiền. Nếu lấy báo cáo sau thử so trực tiếp với ảnh nguồn 20:00, người kiểm sẽ ghi nhầm −20 công nợ và +20 tiền thành lỗi nạp.

Tình huống chỉ xác định số dư còn lại, không quy định cơ chế thanh toán một phần hay khoản dư cụ thể trong SAP. Không dùng bài này để kết luận số dòng mở kỹ thuật sau thu phải bằng số dòng trước thu. Lưu riêng chứng từ thử và không đưa giao dịch đó vào biên bản số dư lúc chốt.

### 7.2. Đơn ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55**, sau ảnh chốt. Theo dõi đơn này trong danh sách phát sinh ngoài hệ thống, không cộng vào số kiểm soát 20:00. Sau khi mở giao dịch, chỉ nhập đúng một lần trên hệ thống được chọn, có bằng chứng đã nhập và người kiểm tra.

Không tự ước lượng giá trị hoặc tác động kế toán của OFF-09 vì đề không cung cấp. Nguyên tắc đối chiếu ở đây là phân biệt đúng thời điểm và chống ghi nhận hai lần, không phải sửa ảnh nguồn để chứa một đơn phát sinh muộn.

## 8. Hồ sơ nghiệm thu và trách nhiệm ký

Một gói bằng chứng tốt phải cho người khác tái lập được kết luận, không chỉ xem ảnh chụp “tổng bằng nhau”.

Tối thiểu lưu:

- Mã lượt, phạm vi, thời điểm chốt và bộ lọc báo cáo.
- Bản nguồn được bảo toàn, phiên bản ánh xạ, nhật ký nạp và danh sách từ chối.
- Liên kết từng khóa nguồn tới chứng từ/dòng đích.
- Báo cáo lượng, giá trị và công nợ chi tiết; bảng nối phân hệ với sổ cái.
- Hai dòng sai R1, chênh lệch trước/sau, nguyên nhân và bằng chứng đặt lại/đảo.
- Kết quả R2, kết quả kiểm trùng và danh sách ngoại lệ chưa đóng.
- Người thực hiện, người kiểm tra, thời điểm kiểm và quyết định.
- Bằng chứng tách giao dịch thử, theo dõi OFF-09 và phát sinh sau mở lại.

| Vai trò | Phần xác nhận |
|---|---|
| Trưởng tài chính | Công nợ chi tiết, tài khoản đối chiếu, tài sản, tiền và sổ cái |
| Trưởng kho | Đúng khóa tồn, số lượng và giá trị trong phạm vi kho |
| Trưởng vận hành | Thời gian, trạng thái tác vụ/giao diện và khả năng phục hồi |
| Ban chỉ đạo | Quyết định cuối theo điều kiện toàn dự án |

Biên bản nghiệp vụ không thay thế nhật ký kỹ thuật, và nhật ký kỹ thuật không thay thế chữ ký xác nhận số liệu. Một lượt đúng số là điều kiện cần, chưa đủ để tự động phê duyệt vận hành; còn phải xác nhận phân quyền, kết nối, khả năng phục hồi và nhân sự trực.

**Điểm nhớ:** kiểm tổng để thấy phạm vi, kiểm chi tiết để thấy sai đối tượng, kiểm liên phân hệ để thấy đúng hạch toán, và luôn giữ ranh giới giờ chốt. Hai số bù nhau không xóa được hai lỗi nghiệp vụ.

