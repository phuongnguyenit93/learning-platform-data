# Phân biệt nạp dữ liệu cho triển khai mới với chuyển đổi hệ thống SAP hiện hữu

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân loại một yêu cầu là nạp dữ liệu ban đầu cho hệ thống mới hay chuyển đổi một hệ thống SAP ERP hiện hữu sang SAP S/4HANA.
- Giải thích vì sao Migration Cockpit không thay thế công cụ chuyển đổi hệ thống.
- Chọn bằng chứng phù hợp cho từng phương án, đồng thời kiểm chứng dữ liệu chủ, khoản mở, tồn kho và sổ cái theo cùng một ảnh chốt.
- Phát hiện trường hợp tổng tiền đúng nhưng đối tượng nghiệp vụ sai và đưa ra quyết định tiếp tục hoặc hoãn có căn cứ.

Trong phạm vi SAP Functional, quyết định kỹ thuật phải phục vụ tính liên tục của tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Một hệ thống khởi động được chưa chứng minh khách hàng đúng, công nợ thu được, kho xuất được hoặc bút toán khớp giữa các phân hệ.

Bài thực hành sử dụng CD-09 trên môi trường thử có thể đặt lại. Không thực hiện thao tác trong hệ thống SAP đang vận hành. Tên ứng dụng, đối tượng di chuyển và điều kiện hỗ trợ phải được kiểm tra theo phiên bản cùng mô hình triển khai của dự án.

## 1. Hai câu hỏi khác nhau, không chỉ hai cách gọi

### Nạp dữ liệu cho triển khai mới

Câu hỏi là: **Hệ thống đích mới cần những dữ liệu nghiệp vụ nào để bắt đầu hoạt động?**

Migration Cockpit phục vụ nạp dữ liệu ban đầu trong triển khai mới. Đơn vị xử lý là migration object, chẳng hạn một nhóm dữ liệu chủ hoặc dữ liệu giao dịch mở thuộc phạm vi đối tượng được hỗ trợ. Nguồn có thể là SAP hoặc không phải SAP; vì vậy “nguồn là ECC” không tự động có nghĩa dự án là chuyển đổi hệ thống. SAP phân biệt phương thức staging tables và direct transfer từ nguồn SAP được hỗ trợ. Xem [SAP: Transition Paths](https://support.sap.com/en/alm/sap-cloud-alm/transformation/btc/transition-paths.html).

“Ban đầu” nói về vai trò dữ liệu trong hệ thống đích, không có nghĩa chỉ có danh mục khách hàng. Dự án còn phải xác định các khoản mở, số dư và tồn kho cần cho vận hành. Không mặc định nạp được mọi chứng từ lịch sử; phải đọc phạm vi của từng đối tượng. SAP mô tả phạm vi khởi đầu này tại [What Data Can Be Migrated?](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/886e1b9bf25245d093a98e0c635818e5.html).

### Chuyển đổi hệ thống hiện hữu

Câu hỏi là: **Làm thế nào chuyển một hệ thống SAP ERP đang có sang SAP S/4HANA theo lộ trình được hỗ trợ?**

Đây là system conversion, không phải lấy một số tệp dữ liệu rồi nạp vào một hệ thống trống. SUM thực hiện chuyển đổi kỹ thuật; nếu nguồn SAP ERP chưa dùng SAP HANA, DMO kết hợp phần di chuyển cơ sở dữ liệu trong quy trình. SUM xử lý cập nhật phần mềm và kích hoạt một phần chuyển đổi dữ liệu; vẫn có các hoạt động ứng dụng trước và sau. Xem [SAP: Software Update Manager, mục System Conversion](https://support.sap.com/en/tools/software-logistics-tools/software-update-manager.html).

Migration Cockpit có thể chuyển dữ liệu nguồn sang mô hình dữ liệu đích khi nạp. Cụm từ “chuyển đổi dữ liệu” trong ngữ cảnh đó **không biến một dự án nạp đối tượng thành system conversion**. Đó là khác biệt giữa xử lý dữ liệu được chọn và chuyển đổi hệ thống ERP. Xem [SAP Help: Before You Start](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/94f7b5a36db64633a4d49623f66e04c7.html).

## 2. Cách phân loại trước khi chọn công cụ

Đọc mô tả dự án và trả lời theo thứ tự:

1. **Đích được thiết lập mới hay là kết quả chuyển đổi hệ thống ERP hiện hữu?** Đừng kết luận dựa vào việc có máy chủ mới hoặc có đổi trung tâm dữ liệu.
2. **Phạm vi là các đối tượng để khởi động vận hành hay hệ thống cùng dữ liệu và quy trình hiện hữu?**
3. **Có yêu cầu giữ lịch sử trong hệ thống hoạt động không?** Nếu có, cần xác nhận lộ trình đáp ứng thay vì hứa Migration Cockpit nạp toàn bộ.
4. **Có sắp xếp lại tổ chức, hợp nhất nhiều hệ thống hoặc chọn lọc lịch sử không?** Khi đó cần đánh giá riêng selective data transition, không tự ghép hai quy trình của bài này.

SAP phân biệt new implementation, system conversion, selective data transition, lift and shift và upgrade. Do đó, đổi nơi đặt máy chủ hay nâng phiên bản một hệ thống đã là SAP S/4HANA không mặc nhiên là system conversion từ SAP ERP. Xem [SAP Learning: Understanding the Concept of an Upgrade and an SAP S/4HANA Conversion](https://learning.sap.com/courses/sap-s-4hana-conversion-and-sap-system-upgrade/understanding-the-concept-of-an-upgrade-and-an-sap-s-4hana-conversion).

Bảng dưới đây là khung câu hỏi làm việc của nhóm dự án, không phải cam kết tự động của công cụ:

| Cần chốt | Phương án nạp ban đầu | Phương án chuyển đổi hệ thống |
|---|---|---|
| Ranh giới dữ liệu | Đối tượng nào được nạp, đối tượng nào không, lịch sử tra ở đâu? | Hệ thống nào được chuyển đổi, dữ liệu nào phải kiểm chứng trước và sau? |
| Định danh | Khóa nguồn đi tới bản ghi đích nào? | Đối tượng và quan hệ nghiệp vụ còn đúng sau chuyển đổi không? |
| Cấu hình | Đích đã sẵn sàng cho dữ liệu và quy trình mới chưa? | Cấu hình hiện hữu cần thích ứng ở điểm nào? |
| Chạy thử | Lượt nạp và các bản ghi thành công, bị từ chối, chưa xử lý | Lượt chuyển đổi, các kiểm tra và hoạt động trước/sau |
| Làm lại | Đặt lại hoặc sửa hợp lệ theo khả năng của đối tượng và môi trường | Làm theo thủ tục chuyển đổi/khôi phục đã phê duyệt |
| Chấp nhận | Dữ liệu đã nạp đúng và quy trình dùng được | Dữ liệu sau chuyển đổi đúng và quy trình dùng được |

Một bản trích xuất Excel, một báo cáo số dư hay mã khóa BP không đủ để nhận diện lộ trình. Hồ sơ thiết kế phải nêu rõ nguồn, đích, phiên bản, phương án, phạm vi lịch sử và bên chịu trách nhiệm.

## 3. Công việc của người tư vấn Functional ở từng nhánh

### 3.1. Nhánh nạp ban đầu với Migration Cockpit

Quy trình khái quát gồm tạo dự án, chọn đối tượng, chuẩn bị dữ liệu, xử lý ánh xạ, mô phỏng, nạp và kiểm tra kết quả. Khả năng và mẫu đối tượng khác nhau theo mô hình triển khai. Người thực hiện cần quyền phù hợp cho loại dữ liệu, không chỉ quyền mở ứng dụng. Xem [SAP Learning: Migrating Data to SAP S/4HANA Cloud Private Edition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/migrating-data-to-sap-s-4hana-cloud-private-edition_a200507c-9d05-4e05-bc27-34b594a90acf).

Với CD-09, chuẩn bị hồ sơ làm việc sau trước khi nạp thử:

- Danh sách khóa nguồn bất biến để truy ngược từng bản ghi.
- Bảng ánh xạ được người lập và người kiểm tra xác nhận, không chỉ xác nhận tổng số dòng.
- Bảng phân công ai chuẩn bị BP, ai xử lý khoản mở và ai ký đối chiếu.
- Ảnh chốt đầu vào, phiên bản tệp, mã lượt chạy và danh sách kết quả.
- Thủ tục xử lý bản ghi đã thành công nếu cần làm lại.

Migration object có thể có đối tượng tiền nhiệm và kế nhiệm. Phải kiểm tra phụ thuộc thay vì tự đặt một thứ tự tải chung cho mọi dự án. Xem [SAP Help: The Migration Object Screen](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/96a80316c2da4cb49b7903f0fabecd76.html).

Trong bài thử, BP của khách phải sẵn sàng trước khoản phải thu phụ thuộc vào BP đó. Nếu BP-B thiếu trường bắt buộc và bị từ chối, không coi AR-02 là đã sẵn sàng chỉ vì dòng khoản phải thu có đủ số tiền. Giữ lỗi của BP-B, sửa dữ liệu chủ, xác nhận thành công rồi mới xử lý phần phụ thuộc theo thủ tục đã chọn.

Mô phỏng và trạng thái nạp thành công không thay cho đối chiếu nghiệp vụ. Công cụ có thể chấp nhận một BP hợp lệ về kỹ thuật nhưng đó lại là BP của khách khác.

### 3.2. Nhánh chuyển đổi hệ thống

Trước chuyển đổi, cần đánh giá các thay đổi liên quan bằng SAP Readiness Check và kế hoạch xử lý tương ứng: simplification items, add-on, mã tùy chỉnh, giao diện, chất lượng tài chính và Customer/Vendor Integration với Business Partner. Không coi báo cáo đánh giá là giấy phép bỏ qua lỗi dữ liệu. Xem [SAP Learning: Performing System Preparation Activities for System Conversions](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/performing-system-preparation-activities-for-system-conversions_c131e647-d7d1-4887-a2ff-c01b25966a52).

Người Functional chuẩn bị tập kiểm chứng có thể lặp lại:

- Cùng kỳ, công ty, tiền tệ, thời điểm chốt và phạm vi đối tượng ở trước và sau.
- Dấu vết từ khách hàng/nhà cung cấp đến BP, khoản mở và tài khoản đối chiếu.
- Dấu vết từ vật tư, vị trí kho, lượng và giá trị đến sổ cái.
- Hồ sơ tài sản có nguyên giá, hao mòn lũy kế và giá trị còn lại.
- Kịch bản nghiệp vụ sau chuyển đổi cùng người có quyền xác nhận.

Đội kỹ thuật vận hành SUM và thủ tục phục hồi theo tài liệu phù hợp. Đội nghiệp vụ xác nhận kết quả sử dụng được; không tự sửa bảng dữ liệu nội bộ để làm báo cáo “khớp”.

**Trong CD-09 không nạp lại bằng Migration Cockpit các số dư và khoản mở vào hệ thống vừa chuyển đổi.** Nếu dữ liệu đã tồn tại sau chuyển đổi, nạp thêm không phải “kiểm chứng”, mà có thể tạo bản ghi trùng hoặc bút toán dư. Khi lệch, cần truy nguyên và xử lý theo quy trình của nhánh chuyển đổi.

## 4. Cùng tiêu chí nghiệp vụ, khác nhật ký kỹ thuật

Đối chiếu phải trả lời ba tầng câu hỏi:

1. **Đầy đủ:** các đối tượng trong phạm vi có mặt đủ không, bản ghi nào bị loại hoặc lỗi?
2. **Đúng quan hệ:** đúng đối tác, chứng từ, hạn thanh toán, vật tư, địa điểm và tài khoản không?
3. **Đúng giá trị và dùng được:** lượng, tiền và bút toán khớp không; quy trình tiếp theo có hoạt động đúng không?

Ví dụ phạm vi kiểm chứng liên phân hệ:

| Luồng nghiệp vụ | Bằng chứng nên liên kết |
|---|---|
| Tài chính và bán hàng | BP khách, khoản phải thu, hạn thanh toán, tài khoản đối chiếu, bước thu tiền |
| Mua hàng và tài chính | BP nhà cung cấp, khoản phải trả, chứng từ nguồn và trạng thái thanh toán |
| Kho và logistics | Vật tư, nhà máy, kho, lô khi có, lượng và giá trị đối chiếu tài khoản tồn |
| Tài sản và sổ cái | Nguyên giá, hao mòn lũy kế, giá trị còn lại, tài khoản liên quan |
| Kiểm soát chi phí và sản xuất | Đối tượng chi phí, dữ liệu chủ và quy trình trong phạm vi thiết kế, quan hệ hạch toán |

Không tự thêm một lệnh sản xuất hoặc số dư CO vào CD-09 vì đề không cung cấp. Bảng trên chỉ mở rộng cách suy nghĩ khi áp dụng vào dự án khác.

Mỗi sai lệch cần có tối thiểu: khóa nguồn, định danh đích, giá trị mong đợi, giá trị thực tế, độ lệch, người xử lý và người kiểm tra. Quy ước của bài:

```text
Chênh lệch = Giá trị đích - Giá trị nguồn
```

Khác số chứng từ kỹ thuật có thể cần bảng truy vết tùy thiết kế; khác người sở hữu khoản phải thu không được bỏ qua chỉ vì tổng tiền bằng nhau.

## 5. Thực hành CD-09: chọn phương án và phát hiện lỗi

### 5.1. Đề bài

Công ty CT09 dùng VND, chốt dữ liệu lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Mọi số tiền dưới đây tính bằng **triệu đồng**. Hai phương án giả định được xem xét độc lập:

- **A:** thiết lập một hệ thống SAP S/4HANA mới và nạp tập dữ liệu khởi đầu.
- **B:** chuyển đổi một hệ thống SAP ERP hiện hữu sang SAP S/4HANA theo lộ trình được hỗ trợ.

Bộ số CD-09 không tự cho biết đang thực hiện A hay B. Bạn phải đọc quyết định kiến trúc dự án. Không chạy A rồi cộng tiếp B.

Ảnh chốt nghiệp vụ:

| Hạng mục | Dữ liệu chuẩn để đối chiếu |
|---|---|
| AR-01 | A-09 → BP-A; 80; hạn 25/09, đã quá hạn tại thời điểm chốt |
| AR-02 | B-09 → BP-B; 50; hạn 12/10, chưa đến hạn |
| AP-01 | BP-C; 70; chưa thanh toán |
| ST-01 | PL1/K01/M01/L01; 100 chiếc × 600.000 đồng = 60 triệu |
| FA-01 | TS-01; nguyên giá 120, hao mòn lũy kế 30, còn lại 90 |
| BK-01 | NH-01; 40; đã đối chiếu sao kê |

Bảng cân đối thử có Nợ: phải thu 130, tồn kho 60, nguyên giá 120, tiền 40. Có: hao mòn 30, phải trả 70, vốn 250. Tổng mỗi bên 350.

Ở R1, chuẩn hóa đã rút cả A-09 và B-09 thành khóa 09. Sau sửa tay, bảng ánh xạ ghép AR-01 sang BP-B, AR-02 sang BP-A. Kết quả vẫn có hai khoản phải thu, tổng 130 và sổ cái cân.

Yêu cầu làm trên giấy hoặc môi trường thử được phép:

1. Với A và B, ghi mục tiêu, công cụ trung tâm, loại nhật ký và cách kiểm chứng. Có được nạp lại khoản mở bằng Migration Cockpit trong B không?
2. Tính chênh lệch theo BP và chỉ ra sai lệch hạn thanh toán. Giải thích tại sao chỉ so tổng 130 là thiếu.
3. Lập kế hoạch làm lại R2 mà không tạo bốn khoản phải thu.
4. Trong nhánh thử riêng của A, bỏ một trường bắt buộc của BP-B để xác định lỗi dữ liệu chủ và tác động lên khoản mở phụ thuộc. Không trộn kết quả nhánh này với R2 chuẩn.
5. Xác định cách trình bày FA-01 và khoản phải thu trong đối chiếu để không cộng số dư hai lần.

Chưa xem phần sau cho tới khi bạn đã lập bảng sai lệch và nêu rõ nhánh A hoặc B.

### 5.2. Tự đối chiếu: nhận diện đúng lộ trình

| Nội dung | A: triển khai mới | B: chuyển đổi hệ thống |
|---|---|---|
| Mục tiêu | Tạo tập dữ liệu khởi đầu trên đích đã chuẩn bị | Chuyển đổi hệ thống ERP hiện hữu, rồi xác nhận dữ liệu và quy trình |
| Trọng tâm công cụ | Migration Cockpit cho đối tượng nằm trong phạm vi hỗ trợ | SUM; DMO khi cần di chuyển sang SAP HANA theo lộ trình |
| Nhật ký | Dự án/đối tượng, ánh xạ, mô phỏng, kết quả nạp và lỗi từng bản ghi | Nhật ký chuyển đổi, kiểm tra trước/sau và các bước ứng dụng liên quan |
| Bằng chứng nghiệp vụ | So ảnh chốt nguồn với dữ liệu đích đã nạp | So dữ liệu trước với dữ liệu sau chuyển đổi |
| Điều không làm | Coi nạp lại đầu vào là tự động không trùng | Nạp thêm chính bộ khoản mở đã chuyển đổi bằng Migration Cockpit |

Lỗi R1 minh họa một kiểm soát nghiệp vụ dùng được cho cả hai phương án. Tuy nhiên, “bảng ánh xạ” của bài không phải khẳng định system conversion luôn có cùng màn hình hoặc cùng thao tác với Migration Cockpit. Ở B, cần truy tìm quan hệ khách/BP trong hồ sơ và nhật ký chuyển đổi tương ứng.

### 5.3. Tự đối chiếu: tổng đúng, khách hàng sai

| Đối tác | Nguồn đúng | Đích R1 | Đích trừ nguồn | Kết luận |
|---|---:|---:|---:|---|
| BP-A | 80 | 50 | -30 | Thiếu giá trị của đúng khách; đang nhận AR-02 |
| BP-B | 50 | 80 | +30 | Thừa giá trị so với đúng khách; đang nhận AR-01 |
| Tổng | 130 | 130 | 0 | Không phát hiện lỗi nếu chỉ kiểm tra tổng |

AR-01 mang hạn 25/09 và đang ở sai BP-B; vì vậy khoản quá hạn thuộc sai khách hàng. AR-02 mang hạn 12/10 nhưng đang ở BP-A. Tổng đúng không bảo đảm danh sách nhắc nợ, đối chiếu khách hàng hoặc bước thu tiền đúng.

Cần giữ nguyên A-09 và B-09 trong khóa truy vết. Quy tắc chuẩn hóa không được làm hai định danh nghiệp vụ khác nhau mất khả năng phân biệt. Đánh dấu cả hai dòng sai, không bù trừ -30 và +30 thành “không có chênh lệch”.

### 5.4. Tự đối chiếu: làm lại có kiểm soát

1. Giữ nhật ký và báo cáo R1; đóng băng bản đầu vào cùng bảng ánh xạ đã dùng.
2. Xác nhận sửa thành AR-01 → BP-A và AR-02 → BP-B bằng người kiểm tra độc lập.
3. Xác nhận thủ tục đặt lại hoặc đảo hợp lệ trên môi trường thử trước R2. Việc xóa dữ liệu chuẩn bị không đồng nghĩa đã xóa chứng từ được tạo ở đích.
4. Làm theo thủ tục của đúng phương án. Với B, không chữa sai bằng nạp thêm qua Migration Cockpit.
5. Chạy R2, lập bảng khóa nguồn → định danh đích → chứng từ/khoản mở thực tế.
6. Kiểm tra đúng một khoản cho mỗi AR-01 và AR-02; đối tác, hạn, tài khoản và tiền phải đúng. Chạy lại cùng đầu vào phải vẫn đáp ứng yêu cầu này, nhưng không giả định công cụ tự bảo đảm nếu chưa chứng minh.
7. Lưu so sánh R1/R2, người thực hiện và người xác nhận.

Trong nhánh bỏ trường bắt buộc, BP-B phải được nhận diện là bị từ chối; ghi rõ AR-02 có bị chặn, bị lỗi hay chưa được xử lý. Sửa BP-B và xác nhận đối tượng tiền nhiệm trước khi xử lý phần phụ thuộc. Không gắn nhãn thành công cho dòng chưa có bằng chứng ở đích.

Đối với số dư:

- FA-01 có giá trị còn lại **120 - 30 = 90**. Không ghi thêm 90 vào sổ cái bên cạnh nguyên giá 120 và hao mòn 30.
- Nếu quy trình nhập khoản mở đã tạo số dư tài khoản đối chiếu, không nhập thêm tổng phải thu 130 hoặc phải trả 70 lần nữa.
- Tồn kho kiểm tra cả **100 chiếc** lẫn **60 triệu** và đúng khóa PL1/K01/M01/L01. Chỉ khớp tiền chưa chứng minh đúng lượng hay đúng địa điểm.
- Tổng Nợ **130 + 60 + 120 + 40 = 350**; tổng Có **30 + 70 + 250 = 350**. Đây là một kiểm soát bổ sung, không thay thế bảng chi tiết.

Không suy diễn tất cả loại khoản mở tạo cùng cơ chế bút toán. Phải kiểm tra thiết kế nạp và tài liệu đối tượng thực tế trước khi quyết định dòng số dư tổng nào được loại khỏi đầu vào.

## 6. Kiểm chứng vận hành và quyết định theo thời gian

### Thử giao dịch không được làm đổi ảnh chốt

Trong **bản sao sau R2**, thử thu 20 triệu cho AR-01. Giá trị phải thu còn lại theo khách là BP-A **60**, BP-B **50**; tiền gửi tăng từ **40 lên 60**. Tổng phải thu sau giao dịch là 110.

Đây là bằng chứng khả năng xử lý tiếp, không phải số dư nguồn lúc 20:00. Giữ ảnh đối chiếu R2 trước giao dịch thử và báo cáo thử riêng. Không dùng số phải thu 110 để kết luận số chốt 130 bị thiếu 20.

### Hai lần diễn tập độc lập

Ở lần đầu, lúc 22:10 dự kiến sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút. Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00 ngày 01/10. Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng.

```text
Thời gian quay lui cần giữ = 45 + 15 + 15 = 75 phút
Mốc quyết định cuối        = 00:00 - 75 phút = 22:45 ngày 30/09
Thời điểm xác nhận R2 dự kiến = 22:10 + 40 + 20 = 23:10
```

R1 chưa được chủ nghiệp vụ ký. Chờ tới 23:10 mới quyết định sẽ vượt mốc quay lui. Theo dữ kiện CD-09, trưởng vận hành báo không đủ cửa sổ dự phòng, ban chỉ đạo quyết định hoãn và bắt đầu khôi phục **trước hoặc tại 22:45**. Không dùng kỳ vọng “có thể xong sớm” thay cho thời gian đã xác nhận.

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch xong trước 22:35. Đây chưa tự động là phê duyệt: phải có xác nhận số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 không nằm trong ảnh chốt 20:00. Sau khi mở giao dịch, nhập đúng một lần vào hệ thống được chọn. Sổ theo dõi cần chỉ ra đã nhập ở đâu, chứng từ nào và ai kiểm tra, tránh nhập vào cả hệ thống khôi phục lẫn hệ thống đích.

## 7. Hồ sơ bàn giao cần tách ba lớp

| Lớp hồ sơ | Nội dung | Bên xác nhận trong CD-09 |
|---|---|---|
| Kỹ thuật | Mã lượt chạy, thời điểm, lỗi, kết quả đặt lại/khôi phục, tình trạng tác vụ và giao diện | Người thực hiện kỹ thuật; trưởng vận hành xác nhận thời gian và phục hồi |
| Nghiệp vụ | Khóa sai/đúng, đối chiếu trước/sau, khoản mở, sổ cái, lượng và giá trị kho, kết quả thử | Trưởng tài chính ký công nợ/sổ cái; trưởng kho ký lượng/giá trị |
| Quyết định dự án | Tiếp tục hay hoãn, căn cứ, mốc quyết định, hệ thống được chọn và điều kiện mở lại | Ban chỉ đạo ký quyết định cuối |

Sau mở lại, theo dõi OFF-09, tác vụ nền, giao diện và số dư. Nhật ký “hoàn tất” không thay chữ ký nghiệp vụ; chữ ký nghiệp vụ không thay bằng chứng phục hồi; biên bản quyết định không thay nhật ký kỹ thuật.

## 8. Những nhầm lẫn cần tránh

- **“Nguồn là SAP nên phải chuyển đổi.”** Nguồn SAP cũng có thể cấp dữ liệu cho triển khai mới; đọc thiết kế đích và phạm vi.
- **“Direct transfer là system conversion.”** Đây là phương thức nạp đối tượng, không phải chuyển đổi toàn hệ thống ERP bằng SUM.
- **“Đã chuyển đổi xong, nạp thêm để chắc chắn.”** Trong CD-09, việc này bị cấm; dữ liệu tồn tại phải được kiểm chứng, không nạp chồng.
- **“Có hai khoản, tổng 130 nên đạt.”** R1 vẫn sai khách hàng và sai người sở hữu khoản quá hạn.
- **“Cân 350 nên không cần kiểm kho.”** Bút toán cân không bảo đảm đủ 100 chiếc hoặc đúng PL1/K01/M01/L01.
- **“R2 đúng thì cứ mở.”** Cần đủ điều kiện vận hành và quyết định trong cửa sổ phục hồi.
- **“Mọi lần diễn tập cộng vào một báo cáo.”** Tách R1, R2, nhánh lỗi dữ liệu chủ, bản sao thử thu tiền và từng lần diễn tập.

## Kết luận

Phân biệt hai phương án bằng **đối tượng được chuyển và trạng thái hệ thống đích**, không bằng tên tệp hay từ “migration”. Migration Cockpit hỗ trợ nạp dữ liệu ban đầu theo đối tượng; system conversion chuyển đổi hệ thống SAP ERP hiện hữu theo lộ trình kỹ thuật và nghiệp vụ tương ứng.

Dù chọn phương án nào, CD-09 chỉ đạt khi đúng khóa, đúng quan hệ, đúng lượng và tiền, xử lý tiếp được và còn đủ điều kiện đưa hệ thống vào phục vụ. **Tổng cân là điều kiện cần của kiểm soát kế toán, không phải bằng chứng toàn bộ dữ liệu đã đúng.**

