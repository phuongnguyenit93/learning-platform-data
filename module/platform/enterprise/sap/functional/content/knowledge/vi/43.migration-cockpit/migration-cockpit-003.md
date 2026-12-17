# Chọn bảng trung gian hoặc chuyển trực tiếp từ hệ thống SAP khi đủ điều kiện

## 1. Mục tiêu và ranh giới

Trong chương **Di chuyển dữ liệu với Migration Cockpit** của SAP Functional, lựa chọn cách di chuyển phải xuất phát từ nguồn dữ liệu, phạm vi nghiệp vụ và khả năng kiểm chứng. Người phụ trách FI, CO, mua hàng, bán hàng, sản xuất và logistics cần thống nhất dữ liệu chủ nào phải có trước, đối tượng nào được chuyển và bằng chứng nào chứng minh kết quả đúng.

Sau bài này, bạn có thể:

- Phân biệt **Migrate Data Using Staging Tables** và **Migrate Data Directly from SAP System**.
- Lập danh sách điều kiện để chấp nhận hoặc bác bỏ phương án chuyển trực tiếp.
- Chọn cách cung cấp dữ liệu cho bảng trung gian mà không nhầm với ghi trực tiếp vào bảng nghiệp vụ.
- Thiết kế cùng một bộ đối chiếu khóa, khoản mở và số dư cho hai cách di chuyển.
- Giải thích vì sao kết nối thành công, số dòng đủ và sổ cái cân vẫn chưa đủ để nghiệm thu.

**Phạm vi áp dụng:** Migration Cockpit phục vụ di chuyển dữ liệu nghiệp vụ trong triển khai mới, không phải công cụ tự chuyển đổi kỹ thuật toàn bộ một hệ thống SAP ERP hiện hữu. System conversion có luồng công cụ, kiểm tra và nhật ký riêng. Trong tình huống CD-09, nếu đang kiểm chứng một hệ thống vừa chuyển đổi, chỉ dùng bộ số để đối chiếu trước và sau; không nạp lại những số liệu ấy bằng Migration Cockpit. SAP cũng phân biệt triển khai mới với các lộ trình chuyển đổi khác trong [Transition Paths](https://support.sap.com/en/alm/sap-cloud-alm/transformation/btc/transition-paths.html).

Tên ứng dụng, đối tượng, điều kiện kết nối và tính năng có thể khác theo edition, release và mức cập nhật. Trước khi thiết kế, phải ghi rõ hệ thống đích là SAP S/4HANA on-premise, Cloud Private Edition hay Cloud Public Edition và tra tài liệu đúng phiên bản. Không áp dụng nguyên một hướng dẫn Basis của on-premise cho Public Edition.

## 2. Hai cách di chuyển khác nhau ở đâu?

### 2.1. Dùng bảng trung gian

Luồng khái quát:

```text
Nguồn SAP / nguồn không phải SAP
  → trích xuất có kiểm soát
  → làm sạch, chuyển đổi và kiểm tra khóa
  → template hoặc công cụ nạp dữ liệu
  → staging tables của migration object
  → chuẩn bị, mapping, mô phỏng và di chuyển bằng Cockpit
  → đối tượng nghiệp vụ ở SAP S/4HANA
```

**Staging tables** là vùng dữ liệu trung gian theo cấu trúc migration object. Cockpit tạo cấu trúc cần thiết; nhóm dự án cung cấp dữ liệu theo đúng cấu trúc đó. Việc một dòng đã có trong staging không có nghĩa dòng ấy đã trở thành chứng từ hoặc dữ liệu chủ hợp lệ ở đích.

Theo [SAP Help: Migrate Data Using Staging Tables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/87ffdbfebd504116b497c02d51ce5b58.html?locale=en-US), bảng có thể nằm trong schema cục bộ hoặc trong SAP HANA từ xa. Có thể dùng template hoặc công cụ phù hợp để cung cấp dữ liệu. Từ đó có hai quyết định riêng:

1. Chọn **staging approach**.
2. Chọn vị trí staging và cách đưa dữ liệu vào đó.

Không nên gọi upload template là một cách di chuyển thứ ba độc lập trong thiết kế này. Nó là một cách cung cấp dữ liệu cho staging. XML/CSV và tùy chọn hỗ trợ thực tế phải lấy từ đối tượng và phiên bản của dự án.

### 2.2. Chuyển trực tiếp từ một hệ thống SAP được hỗ trợ

Luồng khái quát:

```text
Nguồn SAP tương thích
  → kết nối và kịch bản được hỗ trợ
  → chọn phạm vi tổ chức, đối tượng
  → chọn/trích xuất dữ liệu theo quy tắc của đối tượng
  → xử lý mapping, mô phỏng và di chuyển bằng Cockpit
  → đối tượng nghiệp vụ ở SAP S/4HANA
```

“Trực tiếp” chỉ cách lấy dữ liệu từ nguồn SAP, không có nghĩa sao chép tùy ý mọi bảng, bỏ qua chuyển đổi dữ liệu hoặc bỏ qua kiểm tra nghiệp vụ. Trong kịch bản SAP ERP được tài liệu mô tả, lựa chọn dữ liệu có thể dựa trên company code. Phải xem thêm quy tắc chọn riêng của từng migration object.

**Điểm dễ nhầm:** ở những phiên bản có hỗ trợ, dự án direct transfer còn có thể dùng staging tables làm vùng lưu trung gian. Vì vậy, chỉ nhìn thấy bảng staging chưa đủ để kết luận dự án thuộc staging approach. Hãy nhìn cách tạo dự án, kịch bản và cách dữ liệu được chọn từ nguồn. Xem [SAP Help: Using Staging Tables as Intermediate Storage](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/22428f73dc2742d9a637d263e7911b9f.html?locale=en-US).

### 2.3. Bảng so sánh để ra quyết định

| Tiêu chí | Staging approach | Direct transfer |
|---|---|---|
| Nguồn | Có thể tổ chức trích xuất từ SAP hoặc không phải SAP | Chỉ nguồn SAP thuộc kịch bản được hỗ trợ |
| Ai chịu trách nhiệm chuẩn bị đầu vào? | Nhóm trích xuất/chuyển đổi cung cấp dữ liệu theo cấu trúc đích | Nhóm dự án xác nhận phạm vi chọn, chất lượng nguồn và mapping của kịch bản |
| Điểm kiểm soát nổi bật | Đối chiếu được từng bản trích, phiên bản template và kết quả biến đổi | Kiểm soát được hệ thống/client nguồn, kết nối, tiêu chí chọn và kết quả trích |
| Hạ tầng cần tính | Lưu trữ file hoặc staging, quyền truy cập, công cụ trích/nạp | Tương thích nguồn–đích, thành phần cần thiết, kết nối và quyền được hỗ trợ |
| Khi nhiều nguồn phải hợp nhất | Thuận lợi để chuẩn hóa qua một quy trình biến đổi được quản lý | Không mặc nhiên hợp nhất nhiều nguồn vào một dự án |
| Rủi ro điển hình | Sai định dạng, mất khóa, nạp nhầm bản file, công cụ biến đổi sai | Chọn nhầm phạm vi, thiếu đối tượng phụ thuộc, nguồn không tương thích, mapping sai |
| Điều không được miễn | Mô phỏng, xử lý lỗi, đối chiếu và xác nhận nghiệp vụ | Mô phỏng, xử lý lỗi, đối chiếu và xác nhận nghiệp vụ |

Không có quy tắc “dữ liệu lớn thì luôn direct” hoặc “nguồn SAP thì bắt buộc direct”. Khối lượng chỉ là một tiêu chí; phải đo toàn bộ thời gian chuẩn bị, chuyển, sửa lỗi và đối chiếu trong diễn tập.

## 3. Cổng điều kiện cho direct transfer

Chỉ chấp nhận phương án khi mỗi điều kiện cần thiết có bằng chứng. “Chưa biết” là việc cần giải quyết, không được xem như đã đạt.

| Cổng | Câu hỏi phải trả lời | Bằng chứng tối thiểu |
|---|---|---|
| Lộ trình dự án | Đây là nạp dữ liệu cho triển khai mới, hay đang chuyển đổi kỹ thuật hệ thống? | Phạm vi dự án và phương án di chuyển đã duyệt |
| Nguồn–đích | Sản phẩm, release, client nguồn có thuộc kịch bản được hỗ trợ ở release đích? | Danh sách hệ thống và kết quả kiểm tra compatibility theo SAP |
| Danh mục đối tượng | Những dữ liệu cần dùng có migration object phù hợp trong cách di chuyển này không? | Ma trận phạm vi nghiệp vụ ↔ migration object, hạn chế và tiền nhiệm |
| Thành phần và sửa lỗi | Add-on DMIS và SAP Notes cần thiết đã được kiểm tra chưa? | Biên bản kiểm tra của nhóm kỹ thuật theo tài liệu phiên bản |
| Kết nối và quyền | Cơ chế kết nối đúng edition, tài khoản và quyền đủ nhưng không quá rộng? | Kết quả kiểm tra kết nối và quyền chọn/trích xuất có kiểm soát |
| Phạm vi chọn | Company code và các tiêu chí của đối tượng có lấy đúng dữ liệu được duyệt? | Danh sách chọn cùng báo cáo đếm, tổng và mẫu khóa nguồn |
| Chất lượng | Dữ liệu nguồn, bảng mapping và đối tượng phụ thuộc đáp ứng điều kiện đích? | Kiểm tra dữ liệu, danh sách ngoại lệ và người xử lý |
| Khả năng thực hiện | Chạy được trong cửa sổ thử và có cách đặt lại/chạy lại an toàn? | Nhật ký diễn tập, thời gian thực tế và thủ tục phục hồi |

Với SAP S/4HANA on-premise, [SAP Help: Before You Start](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/94f7b5a36db64633a4d49623f66e04c7.html) mô tả RFC, yêu cầu DMIS và các kiểm tra tương thích. Tài liệu này cũng nêu không thể dùng hệ thống SAP S/4HANA làm nguồn của direct transfer trong phạm vi được mô tả. Không suy luận rằng mọi hệ thống mang nhãn SAP đều hợp lệ.

Đối với Public Edition, phải kiểm tra bộ điều kiện riêng, gồm thiết lập communication arrangement của kịch bản direct transfer theo [SAP Help: Before You Start — Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/ebb2eb00cd2b4735be576a6ed1db286e.html). Đây không phải việc tự tạo một RFC theo hướng dẫn on-premise rồi coi như đã đủ.

**Vai trò functional:** xác định đối tượng, phạm vi, quy tắc mapping, phụ thuộc và kết quả mong đợi. Nhóm Basis/tích hợp xác minh tương thích, thành phần và kết nối. Một kết quả kiểm tra kết nối thành công không thay thế xác nhận đối tượng nghiệp vụ đã được hỗ trợ.

## 4. Chọn staging khi nào, và chọn dạng staging nào?

### 4.1. Những lý do có cơ sở

Staging là ứng viên đáng xem xét khi:

- Dữ liệu đến từ phần mềm không phải SAP, file hoặc nhiều hệ thống cần hợp nhất.
- Phải bảo tồn một bản trích tại thời điểm chốt và áp dụng quy tắc chuyển đổi có phiên bản.
- Nguồn SAP không đáp ứng điều kiện direct transfer nhưng có thể trích xuất hợp lệ.
- Nhóm nghiệp vụ cần rà từng ngoại lệ trước khi chuyển dữ liệu vào đối tượng đích.
- Công cụ trích xuất/biến đổi hiện có phù hợp với cấu trúc staging và có thể kiểm toán.

Đây là khuyến nghị thiết kế, không phải lời bảo đảm mọi đối tượng đều nạp được bằng staging. Nếu đối tượng không được hỗ trợ hoặc nghiệp vụ nằm ngoài phạm vi, phải xử lý khoảng trống thiết kế thay vì ép dữ liệu vào một template gần giống.

### 4.2. Cục bộ, từ xa và cách cung cấp dữ liệu

| Lựa chọn | Phù hợp để đánh giá khi | Điều phải kiểm soát |
|---|---|---|
| Staging cục bộ, cung cấp qua template | Bộ dữ liệu và cách chia lô đủ dễ quản lý | Template đúng phiên bản, cấu trúc, định dạng, mã hóa và danh sách file đã nạp |
| Staging cục bộ với công cụ phù hợp nếu được hỗ trợ | Cần tự động hóa nhưng không cần một vùng HANA từ xa | Phương thức được hỗ trợ, quyền và cơ chế ghi nhận kết quả nạp |
| Staging ở SAP HANA từ xa | Cần một vùng trung gian do nhóm dữ liệu quản lý, có quy trình ETL | Kết nối, schema, quyền đọc/ghi, phiên bản biến đổi và đối chiếu lô |

Không chọn HANA từ xa chỉ vì tên gọi có vẻ “doanh nghiệp hơn”. Chi phí vận hành, bảo mật, thời gian thiết lập và năng lực hỗ trợ cũng là một phần của quyết định.

SAP phân biệt cách dùng template với cách dùng HANA trung gian và công cụ ETL trong [SAP Learning: Migrating Data to SAP S/4HANA Cloud Private Edition](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-private-edition/migrating-data-to-sap-s-4hana-cloud-private-edition_a200507c-9d05-4e05-bc27-34b594a90acf). Quyền thay đổi staging phải được giới hạn; vùng này có thể chứa dữ liệu cá nhân và dữ liệu tài chính.

**Không làm:** sửa trực tiếp bảng nghiệp vụ SAP hoặc ghi SQL vào sổ cái để “bỏ qua Cockpit”. Nạp vào staging theo cơ chế được hỗ trợ khác hoàn toàn với sửa bảng nghiệp vụ đích.

## 5. Quy trình kiểm soát tối thiểu cho mỗi phương án

### 5.1. Staging approach

1. **Chốt phạm vi:** nguồn, mốc chốt, đơn vị tiền, đối tượng, số dòng và tổng kiểm soát.
2. **Đọc tài liệu migration object:** trường bắt buộc, cấu trúc cha–con, tiền nhiệm, hạn chế, hậu xử lý và ứng dụng kiểm chứng.
3. **Tạo hoặc vận chuyển dự án theo landscape được phép:** không mặc định có thể tạo trực tiếp ở mọi client thử hoặc sản xuất.
4. **Lấy cấu trúc hiện hành từ dự án:** không thêm/bớt cột hoặc đổi tiêu đề template tùy ý.
5. **Trích xuất và chuyển đổi có kiểm soát:** giữ khóa nguồn nguyên gốc, ghi phiên bản quy tắc, kiểm tra khóa trùng và quan hệ tham chiếu.
6. **Đưa dữ liệu vào staging:** lưu mã lô, kết quả từng dòng và liên kết tới bản trích đã chốt.
7. **Chuẩn bị dữ liệu, xử lý mapping và mô phỏng:** giải quyết lỗi theo đối tượng; không hiểu mô phỏng đạt là đã tạo dữ liệu nghiệp vụ.
8. **Di chuyển và kiểm chứng:** kiểm tra kết quả trong ứng dụng nghiệp vụ, không chỉ màn hình trạng thái của Cockpit.
9. **Giữ bằng chứng:** bản trích, mapping, nhật ký, lỗi, kết quả đối chiếu và người xác nhận.

Chi tiết tạo dự án, chọn database connection và xem tiền nhiệm được nêu trong [SAP Help: Creating Migration Projects — Staging](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/8365d5d936b9443da01194b760a54165.html?ai=true). Thứ tự thao tác cụ thể phải khớp edition/release đang dùng.

### 5.2. Direct transfer

1. Hoàn thành các cổng điều kiện ở mục 3.
2. Ghi rõ hệ thống/client nguồn, kịch bản, connection và các tiêu chí chọn được duyệt.
3. Chọn migration object phù hợp; rà tiền nhiệm và phạm vi chọn riêng của đối tượng.
4. Chọn/trích xuất dữ liệu, kiểm tra số dòng, khóa và tổng trước khi tiến hành các bước tiếp theo.
5. Xử lý mapping, mô phỏng, sửa lỗi và di chuyển theo luồng của phiên bản.
6. Đối chiếu kết quả nghiệp vụ bằng cùng tiêu chí mà phương án staging phải đáp ứng.
7. Lưu thông số lựa chọn và nhật ký đủ để tái lập lượt thử.

Theo [SAP Help: Creating Migration Projects — Direct Transfer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/75be3f04d79d4bbc9727a234fce513b5.html), dự án gắn với nguồn cụ thể; đổi hệ thống hoặc client nguồn cần tạo/copy dự án theo hướng dẫn, không chỉ sửa connection. Vì vậy, phải quản lý riêng danh tính nguồn của từng lượt thử.

**Không phải đồng bộ liên tục:** direct transfer không miễn việc khóa giao dịch, xử lý giao diện hay xác định dữ liệu phát sinh ngoài ảnh chốt. Nếu nguồn tiếp tục thay đổi mà không có quy tắc chốt rõ, việc trích lại có thể tạo một tập dữ liệu khác.

## 6. Những kiểm tra functional không phụ thuộc cách di chuyển

### 6.1. Khóa và mapping

Phân biệt ba lớp:

- **Khóa nguồn:** nhận diện đúng bản ghi trong nguồn.
- **Giá trị nghiệp vụ nguồn:** mã khách hàng, đơn vị tổ chức, tài khoản, vật tư, ngày hạn…
- **Khóa/giá trị đích:** kết quả mapping theo thiết kế đã duyệt.

Một khóa nguồn duy nhất không có nghĩa một khách hàng luôn chỉ có một chứng từ. Ngược lại, hai mã khách khác nhau không được tự rút gọn thành cùng khóa chỉ vì có phần đuôi giống nhau. Nếu thật sự hợp nhất đối tác, cần thiết kế và phê duyệt riêng; CD-09 không cho phép hợp nhất hai khách hàng.

Nên có báo cáo truy vết dạng:

| Khóa nguồn | Đối tác nguồn | Đối tác đích dự kiến | Chứng từ đích thực tế | Giá trị | Hạn thanh toán | Kết quả |
|---|---|---|---|---:|---|---|
| Một mã được giữ nguyên | Mã nguyên gốc | Mapping đã duyệt | Liên kết từ kết quả di chuyển | Cùng đơn vị tiền | Ngày chính xác | Đúng/sai và nguyên nhân |

### 6.2. Thứ tự phụ thuộc

Đọc tiền nhiệm của từng migration object thay vì áp dụng một thứ tự tổng quát cho mọi release. Về nghiệp vụ, dữ liệu cấu hình và dữ liệu chủ liên quan phải sẵn sàng trước dữ liệu giao dịch phụ thuộc vào chúng.

Ví dụ kiểm tra:

- BP với vai trò và dữ liệu công ty cần thiết trước khoản mở phải thu/phải trả.
- Dữ liệu vật tư và đơn vị tổ chức liên quan trước tồn kho.
- Dữ liệu chủ tài sản và thiết kế chuyển số dư tài sản trước khi kiểm chứng nguyên giá, hao mòn và giá trị còn lại.

Đây là quan hệ nghiệp vụ cần xác minh, không phải tên migration object hay danh sách thứ tự kỹ thuật dùng được cho mọi hệ thống.

### 6.3. Tiền, số lượng và không ghi trùng

Đối chiếu theo đối tác, chứng từ, tài khoản, tiền tệ, hạn thanh toán và khóa tổ chức liên quan. Tổng phải thu đúng không chứng minh từng khách hàng đúng.

Trong CD-09, số liệu đề bài tính bằng **triệu đồng**, nhưng trường giá trị VND của đầu vào phải theo quy tắc của template/đối tượng. Không nhập 80 khi ý nghĩa nghiệp vụ là 80.000.000 VND chỉ vì báo cáo học tập trình bày theo triệu.

Hai quy tắc chống ghi trùng quan trọng:

- Nếu nạp khoản mở đã tạo số dư trên tài khoản đối chiếu, không nạp thêm số dư tổng tương ứng.
- Tài sản FA-01 có nguyên giá 120, hao mòn 30, giá trị còn lại 90 triệu đồng. Không ghi thêm 90 như một số dư sổ cái độc lập ngoài các giá trị cấu thành.

## 7. Thực hành CD-09: lập quyết định và phát hiện mapping sai

### 7.1. Dữ kiện dùng cho bài này

Công ty **CT09**, tiền tệ **VND**, chốt nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng dưới tính bằng **triệu đồng**.

| Khóa nguồn | Khách hàng nguồn | BP đích đúng | Giá trị | Hạn thanh toán |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026, đã quá hạn tại mốc chốt |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026, chưa đến hạn tại mốc chốt |

Các tổng kiểm soát liên quan của ảnh chốt: phải thu 130, phải trả 70, tồn kho 60, nguyên giá tài sản 120, hao mòn lũy kế 30 và tiền gửi 40. Vốn là 250; bảng cân đối thử có tổng Nợ và tổng Có đều 350.

Ở R1, chuẩn hóa sai làm A-09 và B-09 cùng thành khóa 09. Bảng mapping sau đó bị sửa tay thành:

| Khóa nguồn | Mapping R1 |
|---|---|
| AR-01 | BP-B |
| AR-02 | BP-A |

R1 vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. CD-09 không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào.

Bộ dữ kiện không xác nhận sản phẩm/release nguồn hoặc khả năng kết nối. Do đó, chưa có cơ sở khẳng định direct transfer đủ điều kiện. Hai nhánh sau là **giả định thiết kế để so sánh**, không phải thông tin bổ sung về hệ thống thực tế của CT09:

- **Nhánh S:** dữ liệu được bàn giao qua bản trích, chưa có bằng chứng nguồn SAP đủ điều kiện. Đánh giá staging approach và kiểm tra đối tượng hỗ trợ.
- **Nhánh D:** giả sử nguồn SAP đã vượt qua toàn bộ cổng tương thích, kết nối và đối tượng. Đánh giá direct transfer trên một đích thử độc lập.

Không nạp cả hai nhánh lên cùng một bộ số dư đích.

### 7.2. Yêu cầu tự làm

1. Lập quyết định một trang cho mỗi nhánh: phương án, điều kiện chưa đủ, dữ liệu chủ tiền nhiệm, người cung cấp bằng chứng và tiêu chí chấp nhận.
2. Với nhánh S, chỉ ra phải kiểm tra khóa ở đâu trước và sau bước chuyển đổi. Với nhánh D, chỉ ra phải lưu những tham số chọn nào và kiểm tra tập dữ liệu đã chọn ra sao.
3. Tính số dư phải thu R1 theo BP và chênh lệch theo quy ước **đích trừ nguồn đúng**. Giải thích tại sao tổng 130 không phát hiện được lỗi.
4. Đánh dấu hai dòng sai, sửa mapping và nêu cách chuẩn bị R2 mà không tạo thêm hai khoản mới.
5. Trên một nhánh thử riêng, bỏ một trường bắt buộc của BP-B theo đúng tài liệu đối tượng đang thử. Nêu kết quả phải kiểm tra ở dữ liệu chủ, khoản mở phụ thuộc và nhật ký.
6. Định nghĩa bằng chứng để xác nhận chạy lại cùng đầu vào R2 không tạo khoản trùng.
7. Giải thích vì sao không thể chọn tiếp tục vận hành chỉ vì đã đổi từ staging sang direct transfer.

Giữ phần trả lời của bạn riêng trước khi đọc phần tự đối chiếu.

## 8. Tự đối chiếu

### 8.1. Quyết định lựa chọn

**Nhánh S:** staging là phương án có thể thiết kế từ bản trích, nhưng vẫn phải xác minh migration object, quyền, vị trí staging và khả năng đáp ứng cửa sổ thử. Không được kết luận “mọi dữ liệu đều nạp được”.

**Nhánh D:** direct transfer là ứng viên khi những điều kiện giả định đã có bằng chứng. Cần lưu hệ thống/client nguồn, kịch bản, phạm vi chọn và đối tượng. Không cần tạo thêm một đường nạp file cho cùng các khoản mở chỉ để “chắc ăn”.

**Hồ sơ thực tế của CT09:** chưa đủ thông tin để phê duyệt direct transfer. Kết luận hợp lệ là yêu cầu hoàn tất cổng điều kiện, không tự suy ra nguồn đang là SAP ERP và cũng không tuyên bố direct transfer chắc chắn không thể dùng.

Một phương án có thể dùng staging cho nhóm dữ liệu này và direct cho nhóm khác nếu thiết kế cho phép. Khi đó phải chia quyền sở hữu dữ liệu rõ ràng, kiểm soát tiền nhiệm và ngăn cùng một đối tượng/bản ghi được nạp hai lần.

### 8.2. Kết quả đối chiếu R1

| BP | Nguồn đúng | Đích R1 | Đích trừ nguồn | Nhận xét |
|---|---:|---:|---:|---|
| BP-A | 80 | 50 | -30 | Thiếu 30 so với đúng khách hàng |
| BP-B | 50 | 80 | +30 | Thừa 30 so với đúng khách hàng |
| Tổng | 130 | 130 | 0 | Tổng khớp nhưng hai khoản bị hoán đổi |

AR-01 phải thuộc BP-A và đã quá hạn; khi sang BP-B, khoản quá hạn bị gắn sai khách hàng. Lỗi có thể ảnh hưởng nhắc nợ, thu tiền và xác nhận công nợ dù tổng sổ cái không đổi.

Cần truy vết cả **AR-01 → BP-A** và **AR-02 → BP-B**, số tiền, hạn thanh toán, tài khoản và liên kết chứng từ. Không chỉ sửa nhãn khách hàng trên báo cáo rồi ký.

### 8.3. Sửa và kiểm tra R2

- Giữ nguyên bằng chứng R1; đánh dấu hai dòng sai cùng phiên bản chuẩn hóa và mapping.
- Sửa quy tắc giữ mã A-09/B-09 và mapping AR-01/BP-A, AR-02/BP-B.
- Kiểm tra không trùng khóa và không mất bản ghi sau chuẩn hóa.
- Dùng thủ tục đặt lại hoặc đảo hợp lệ đã được phê duyệt cho môi trường thử, xác nhận trạng thái nền trước R2.
- Thực hiện R2 từ cùng đầu vào đã chốt; không nạp chồng hai khoản mới lên R1.
- Sau R2, mỗi khóa AR-01 và AR-02 phải có đúng một khoản tương ứng trong tập đích cần đối chiếu; BP-A là 80, BP-B là 50, tổng là 130 và chênh lệch từng khoản bằng 0.

Yêu cầu chạy lại không tạo trùng là **tiêu chí kiểm thử**, không phải tính chất được mặc định của mọi migration object. Phải biết lần trước dòng nào chưa nạp, đã nạp hay chưa rõ trạng thái trước khi quyết định thử lại. Không dùng việc xóa nhật ký hoặc tạo project mới làm bằng chứng rằng dữ liệu nghiệp vụ cũ đã được xóa.

Trong nhánh thiếu trường bắt buộc BP-B, cần giữ lỗi từ chối của BP-B và xác minh không có khoản mở mồ côi được coi là thành công. Hoàn thiện dữ liệu chủ, xử lý lại theo cơ chế được hỗ trợ, xác nhận BP-B hợp lệ rồi mới tiếp tục phần phụ thuộc chưa hoàn tất. Không mặc định toàn bộ lô luôn hoàn tác cùng nhau, cũng không nạp lại mọi dòng đã thành công.

### 8.4. Kiểm tra nghiệp vụ sau nạp

Trong **bản sao sau R2**, thử thu 20 triệu cho AR-01 theo quy trình thu tiền được cấu hình. Đối chiếu liên kết thanh toán với đúng khoản:

- BP-A còn phải thu 60.
- BP-B vẫn còn phải thu 50.
- Tổng phải thu còn 110.
- Tiền gửi tăng từ 40 lên 60 triệu đồng.

Cách thể hiện khoản còn lại phụ thuộc cách hạch toán thanh toán của bài thử; điều cần chứng minh là số dư và tham chiếu về AR-01 đúng. Đây là giao dịch kiểm chứng trên bản sao, phải loại khỏi biên bản số dư chốt 20:00.

## 9. Phương án di chuyển không thay thế quyết định vận hành

CD-09 có hạn phục vụ trở lại lúc 00:00 ngày 01/10. Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, nên mốc quyết định cuối là **22:45**.

Tại 22:10, sửa và chạy R2 dự kiến cần 40 phút, kiểm chứng thêm 20 phút, tức chỉ xác nhận được lúc 23:10. Không được giả định direct transfer sẽ nhanh hơn để bỏ qua mốc 22:45 khi chưa có kết quả diễn tập chứng minh. Theo dữ kiện của lượt này, phải hoãn và bắt đầu khôi phục trước hoặc tại 22:45; không ký R1 và không chờ tới 23:10.

Ở lần diễn tập độc lập sau, R2 đúng và thử giao dịch xong trước 22:35 cũng chưa tự động đồng nghĩa được mở hệ thống. Cần xác nhận số dư, phân quyền, kết nối, phục hồi và nhân sự trực. Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 chỉ được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch, không đưa vào ảnh chốt 20:00.

Đây là quyết định dự án dựa trên mức sẵn sàng vận hành, khác với trạng thái kỹ thuật “migrated” của một đối tượng.

## 10. Hồ sơ lựa chọn và tiêu chí hoàn thành

Một biên bản ngắn nhưng đủ kiểm toán nên chứa:

| Mục | Nội dung cần lưu |
|---|---|
| Danh tính | Mã dự án/lượt chạy, edition/release đích, hệ thống/client nguồn, mốc chốt |
| Lựa chọn | Staging hay direct; nếu có staging, ghi vị trí và vai trò của staging |
| Phạm vi | Đối tượng, khóa nguồn, tiêu chí chọn, loại dữ liệu không chuyển |
| Phụ thuộc | Tiền nhiệm, thứ tự thực hiện, điều kiện cho phép đi tiếp |
| Biến đổi | Phiên bản quy tắc chuẩn hóa, mapping và các thay đổi đã duyệt |
| Kết quả | Dòng thành công, từ chối, chưa rõ trạng thái; chứng từ/đối tượng đích |
| Đối chiếu | Số lượng, tiền, khóa, đối tác, hạn, tài khoản và ngoại lệ |
| Chạy lại | Cách đặt lại/đảo, trạng thái nền, bằng chứng không nạp chồng |
| Trách nhiệm | Người thực hiện, người kiểm tra, xác nhận nghiệp vụ và quyết định cuối |

Trong CD-09, trưởng tài chính ký công nợ và sổ cái; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Nhật ký kỹ thuật không thay thế các xác nhận này.

**Nguyên tắc chốt:** chọn cách di chuyển dựa trên điều kiện có bằng chứng; nghiệm thu dựa trên dữ liệu và nghiệp vụ đúng. Dù dùng staging hay direct transfer, không chấp nhận một kết quả chỉ đúng tổng nhưng sai người, sai khoản hoặc sai thời điểm.

