# Thiết lập plant, storage location và phạm vi quản lý tồn kho

Khi người dùng nói “tạo thêm một kho”, functional cần xác định họ muốn quản lý điều gì: một đơn vị vận hành mới, một phần tồn trong đơn vị hiện tại, một khu vực hoặc ô kệ vật lý, hay một loại hàng có điều kiện sử dụng riêng. Chọn sai cấp tổ chức có thể làm thay đổi phạm vi mua hàng, kế hoạch, định giá và các giao dịch nội bộ ngoài ý muốn.

Bài học trình bày cách thiết kế và kiểm chứng plant, storage location trong bối cảnh SAP S/4HANA. Mục tiêu là lập được cấu trúc phù hợp, thiết lập đúng quan hệ với kế toán và chứng minh số lượng được quản lý ở đúng nơi. Không mang nguyên mô hình này sang SAP Business One hoặc một ứng dụng kho khác mà chưa xác nhận mô hình tổ chức tương ứng.

Các mã và số liệu trong bài là giả định học tập. Đường dẫn cấu hình chỉ áp dụng khi môi trường cho phép dùng IMG theo mô hình được nêu; môi trường cloud có thể sử dụng hoạt động cấu hình hoặc công cụ tổ chức khác.

## 1. Phân biệt plant và storage location

**Plant** là đơn vị tổ chức vận hành có vai trò trong các hoạt động như mua hàng, sản xuất, tồn kho hoặc kế hoạch vật tư. Nó có thể đại diện cho nhà máy, trung tâm phân phối hoặc địa điểm vận hành theo thiết kế, không chỉ là nơi sản xuất.

**Storage location** là phần phân chia trong plant để phân biệt các lượng tồn của vật tư. Một plant có thể có nhiều storage location. Trong mô hình S/4HANA được mô tả, plant gắn với một mã công ty; cùng mã công ty có thể có nhiều plant. [Nguồn: SAP Learning — cấu trúc tổ chức cho quản lý tồn kho và giao hàng](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/maintaining-the-organizational-units-for-delivery-processing_d4f1e693-5e4f-4dce-9f22-ba50d7d12ca6).

Ví dụ cấu trúc:

```mermaid
flowchart TD
    C[C100 - mã công ty] --> P1[P100 - cơ sở sản xuất]
    C --> P2[P200 - trung tâm phân phối]
    P1 --> S11[P100 / S001 - kho nguyên liệu]
    P1 --> S12[P100 / S002 - khu vực cấp phát]
    P2 --> S21[P200 / S001 - kho hàng phân phối]
```

Storage location S001 có thể được dùng làm mã ở nhiều plant; từng tổ hợp plant/storage location là đối tượng cần phân biệt. P100/S001 và P200/S001 không phải cùng một nơi quản lý tồn chỉ vì trùng mã S001.

Khi thiết kế giao tiếp, báo cáo hoặc phân quyền, không giữ riêng storage location rồi bỏ plant khỏi khóa nếu điều đó làm mất tính duy nhất.

## 2. Không đồng nhất storage location với mọi khái niệm “kho”

| Khái niệm | Câu hỏi nó giúp trả lời | Điều không tự suy |
|---|---|---|
| Plant | Đơn vị vận hành nào chịu trách nhiệm cho lượng vật tư? | Mỗi tòa nhà hoặc mỗi phòng đều phải là một plant |
| Storage location | Phần tồn nào trong plant cần theo dõi riêng? | Mỗi storage location có một giá vật tư riêng |
| Warehouse number và cấu trúc kho chuyên sâu | Hoạt động kho được quản lý trong phạm vi nào? | Luôn tương ứng một-một với storage location |
| Storage bin/ô lưu trữ | Hàng nằm tại vị trí chi tiết nào? | Cần tạo một storage location cho mỗi ô kệ |
| Loại tồn/trạng thái tồn | Hàng được phép sử dụng trong điều kiện nào? | Đặt tên kho “cách ly” tự làm hàng bị chặn |
| Lô, số sê-ri hoặc loại tồn đặc biệt | Thuộc tính và quan hệ sở hữu/theo dõi nào cần giữ? | Chỉ cần plant và storage location là đủ mọi khóa tồn |

Nếu dùng EWM, cấu trúc kho và ánh xạ tổ chức phải được thiết kế thêm. Tài liệu SAP mô tả liên kết giữa tổ hợp plant/storage location trong ERP với warehouse number liên quan, đồng thời phân biệt mức theo dõi vị trí kho. [Nguồn: SAP Learning — Outlining Warehouse Structures](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/outlining-warehouse-structures).

Không tạo hàng nghìn storage location chỉ để biểu diễn từng kệ khi nhu cầu thực tế là quản lý bin và tác vụ kho. Ngược lại, một trường địa chỉ hoặc bin mô tả đơn giản không tự thay thế quy trình quản lý kho chuyên sâu.

## 3. Chọn cấp tổ chức từ yêu cầu nghiệp vụ

Trước khi mở cấu hình, hỏi các câu hỏi sau:

1. Địa điểm mới thuộc mã công ty nào và có thay đổi phạm vi kế toán không?
2. Có cần quản lý kế hoạch, mua hàng, sản xuất hoặc cung ứng riêng theo đơn vị vận hành không?
3. Chỉ cần tách lượng tồn hay còn cần phân biệt điều kiện sử dụng, quyền sở hữu hoặc định giá?
4. Có luồng chuyển nội bộ cần chứng từ, thời gian vận chuyển hoặc xác nhận nhận riêng không?
5. Có cần quản lý ô kệ, lấy hàng, xếp hàng và tác vụ kho bằng EWM/WMS không?
6. Báo cáo, kiểm kê và phân quyền cần tách ở mức nào?
7. Hệ thống bên ngoài đang nhận diện địa điểm bằng mã gì?

### Ví dụ quyết định

| Yêu cầu | Hướng xem xét | Cần làm rõ trước khi chốt |
|---|---|---|
| Tách kho nguyên liệu và khu vực cấp phát trong cùng cơ sở | Storage location hoặc cấu trúc kho phù hợp | Cách cấp phát, kiểm kê, kế hoạch và xác nhận di chuyển |
| Mở cơ sở vận hành có quy trình cung ứng riêng | Đánh giá plant mới | Kế toán, định giá, kế hoạch, mua/bán và liên kết logistics |
| Quản lý từng ô kệ | Cấu trúc kho/bin phù hợp | Phạm vi WMS/EWM và cách quản lý tác vụ |
| Tách hàng kiểm tra chất lượng | Trạng thái tồn và quy trình chất lượng; có thể kết hợp địa điểm | Điều kiện giải phóng hàng, quyền và khả năng đáp ứng |
| Theo dõi vật tư của bên khác gửi | Loại tồn/quan hệ sở hữu phù hợp | Không gộp với tồn sở hữu của doanh nghiệp chỉ bằng tên kho |

Đây là hướng khảo sát, không phải quy tắc tự động chọn cấu hình. Functional cần nối yêu cầu với khả năng của sản phẩm/phiên bản và thiết kế đang áp dụng.

## 4. Tách phạm vi quản lý số lượng khỏi phạm vi định giá

Plant và storage location giúp xác định nơi theo dõi lượng; **valuation area** xác định phạm vi định giá vật tư theo cấu hình áp dụng.

Tài liệu SAP mô tả các lựa chọn mức định giá và yêu cầu xác định mức này trước khi tạo dữ liệu vật tư, phát sinh nghiệp vụ tồn kho. Vì vậy, phải kiểm tra thiết lập hiện hữu thay vì đổi mức định giá như một tham số bổ sung thông thường. [Nguồn: SAP Learning — company code và valuation area](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s4hana-materials-management/determining-the-relevance-of-company-codes-and-valuation-areas).

Trong bài thực hành, giả định **định giá ở cấp plant**. S001 và S002 cùng thuộc P100, nên việc tách lượng giữa hai storage location không tự tạo hai mức giá độc lập.

Ví dụ, vật tư có 60 chiếc ở plant với tổng giá trị 6.000.000 VND. Chuyển 15 chiếc từ S001 sang S002, không đổi vật tư, loại định giá hoặc điều kiện liên quan, không làm giá trị toàn plant tăng thêm 1.500.000 VND. Giá trị đó chỉ được phân tích theo lượng ở địa điểm mới trong mô hình đơn giá cố định của bài.

Khi báo cáo cần chi tiết giá trị theo storage location, cần xác nhận đó là số liệu được nguồn báo cáo cung cấp hay giá trị tính toán từ lượng và căn cứ giá. Không gọi một phép phân bổ báo cáo là một valuation area mới.

## 5. Chuẩn bị hồ sơ cấu trúc trước khi thiết lập

Dùng bảng thiết kế ngắn cho từng đối tượng.

| Trường thiết kế | Ví dụ học tập | Ý nghĩa cần kiểm tra |
|---|---|---|
| Plant | P100 | Mã, tên, mục đích vận hành và tính duy nhất |
| Mã công ty được gán | C100 | Phạm vi kế toán của plant |
| Địa chỉ/đặc điểm tổ chức | Dữ liệu giả định được lớp học cấp | Địa chỉ, quốc gia, lịch và dữ liệu bắt buộc theo môi trường |
| Storage location nguồn | S001 — nguyên liệu | Phần tồn được theo dõi và người phụ trách |
| Storage location đích | S002 — cấp phát | Phạm vi sử dụng và quy trình chuyển |
| Mức định giá | Plant, đã được xác nhận | Không tự thay đổi để phục vụ một ca thử |
| Quản lý kho chuyên sâu | Không dùng trong bài cơ bản | Nếu có, phải bổ sung ánh xạ và quy trình |
| Dữ liệu vật tư | VT01 | Các phần dữ liệu cần thiết tại P100 và storage location |
| Quy tắc quyền | Theo tài khoản lớp học | Quyền cấu hình và quyền giao dịch là hai phần riêng |

Nếu tạo plant từ mẫu, liệt kê những dữ liệu được sao chép và cần rà soát. Không giả định sao chép mã plant sẽ tạo đầy đủ một cơ sở vận hành mới, bao gồm mọi dữ liệu vật tư, tài khoản, tích hợp và vai trò.

## 6. Trình tự thiết lập plant

Thực hiện trong môi trường cấu hình/đào tạo đã được giao. Phạm vi hoạt động và cách ghi nhận thay đổi phải theo mô hình triển khai của dự án.

### 6.1. Xác nhận điều kiện trước

- Đúng sản phẩm, phiên bản và môi trường cho phép thiết lập.
- C100 đã tồn tại và có dữ liệu kế toán cần thiết cho tình huống.
- P100 là mã được phép dùng, không thuộc đối tượng đang có người khác sử dụng.
- Mục đích plant, dữ liệu tổ chức và các quan hệ cần thiết đã được xác định.
- Có quyền thực hiện phần cấu hình được giao.

### 6.2. Tạo hoặc sao chép plant theo phương án đã chọn

Trong môi trường S/4HANA có IMG tương ứng, tìm hoạt động định nghĩa/duy trì plant thuộc Enterprise Structure, phần Logistics – General. Nếu dùng công cụ tổ chức cloud, thực hiện hoạt động tương ứng được tài liệu đúng môi trường chỉ dẫn; không mặc định có cùng đường dẫn SAP GUI.

Nhập mã, tên và các thuộc tính bắt buộc theo bộ dữ liệu. Khi sao chép từ plant mẫu, kiểm tra từng nhóm thuộc tính được mang theo, đặc biệt những dữ liệu gắn với địa điểm, quốc gia, lịch và tham chiếu tổ chức.

Lưu theo cơ chế thay đổi của môi trường, rồi mở lại để kiểm tra dữ liệu. Một thông báo lưu không thay cho việc xác nhận quan hệ với mã công ty.

### 6.3. Gán plant vào mã công ty đúng

Mở hoạt động gán plant vào company code tương ứng và xác nhận P100 → C100. Sau lưu, đọc lại quan hệ bằng chức năng xem/cấu hình phù hợp.

Một plant chỉ thuộc một mã công ty trong mô hình đang xét. Không dùng một plant chung để trộn tồn của hai mã công ty rồi chỉ phân biệt bằng storage location.

Nếu plant đã có dữ liệu chủ, tồn hoặc giao dịch, đổi mã công ty không phải thao tác tổ chức thông thường. Cần đánh giá phạm vi thay đổi và phương án chuyển dữ liệu/nghiệp vụ; không chỉ sửa dòng gán để giải quyết một báo cáo.

### 6.4. Kiểm tra các liên kết phục vụ quy trình

Gán company code mới là điều kiện tổ chức cơ bản. Để plant thực hiện mua, bán hoặc sản xuất, cần các quan hệ và thiết lập có liên quan theo thiết kế: phạm vi mua hàng, nguồn giao, kế hoạch, tham số tồn kho, dữ liệu vật tư và điều kiện kế toán.

Chỉ bổ sung những phần thuộc quy trình được giao, nhưng ghi rõ các phần chưa có. Không gọi plant đã “sẵn sàng mọi phân hệ” chỉ vì mã tồn tại và đã gán company code.

## 7. Thiết lập storage location trong đúng plant

Trong bối cảnh IMG phù hợp, tài liệu SAP hướng dẫn tạo storage location theo plant qua **Enterprise Structure → Definition → Materials Management → Maintain Storage Location**. [Nguồn: SAP Learning — Customizing: Storage Location](https://learning.sap.com/courses/exploring-basic-data-for-manufacturing-and-product-management-in-sap-s-4hana/customizing-storage-location_d9713879-2959-4d45-aff0-8a2a36e48fd2).

Thực hiện:

1. Chọn đúng plant P100 trước khi thêm dòng.
2. Tạo S001 với mô tả “Nguyên liệu” và S002 với mô tả “Cấp phát” theo bộ dữ liệu.
3. Bổ sung địa chỉ hoặc thuộc tính bắt buộc nếu môi trường yêu cầu.
4. Lưu và mở lại danh sách của P100.
5. Kiểm tra tổ hợp P100/S001 và P100/S002, không chỉ tìm chuỗi S001 trong toàn hệ thống.

Nếu cùng mã S001 tồn tại ở P200, không sửa mô tả hoặc dữ liệu của nó khi nhiệm vụ chỉ thuộc P100.

### 7.1. Tên không tạo ra kiểm soát nghiệp vụ

Đặt tên S002 là “Cấp phát” không tự làm mọi vật tư ở đó được tiêu hao cho sản xuất. Đặt tên “Hàng khóa” không tự thay đổi loại tồn hoặc ngăn giao hàng.

Nếu yêu cầu là chặn sử dụng, loại trừ một nguồn cung hoặc hạn chế một nhóm người dùng, cần thiết kế đúng trạng thái tồn, quy tắc kế hoạch/khả năng đáp ứng, quyền và quy trình. Mô tả storage location chỉ giải thích mục đích tổ chức.

### 7.2. Tạo mã tổ chức và tạo dữ liệu vật tư là hai bước

Có P100/S001 trong cấu trúc không tự chứng minh VT01 đã đủ dữ liệu để nhập hoặc xuất tại đó. Phải kiểm tra phần dữ liệu vật tư ở plant, định giá, đơn vị và các dữ liệu storage location liên quan.

Việc hệ thống cho phép tạo dữ liệu storage location của vật tư tự động hay cần duy trì trước phụ thuộc thiết lập và nghiệp vụ. Không dựa vào một lần ghi nhận thành công để suy rằng mọi vật tư đều được tự mở tại mọi storage location.

## 8. Xác định phạm vi tồn cần theo dõi

Một báo cáo tồn chỉ có plant và storage location có thể chưa đủ cho mọi quy trình. Cần xác định những chiều có ý nghĩa trong tình huống.

| Chiều tồn | Câu hỏi |
|---|---|
| Vật tư và đơn vị | Đang đếm đối tượng gì, dùng đơn vị nào? |
| Plant/storage location | Lượng thuộc đơn vị và phần tồn nào? |
| Loại tồn | Tự do sử dụng, đang kiểm tra hoặc bị chặn theo thiết kế? |
| Lô/số sê-ri | Có cần truy vết hoặc kiểm soát theo đối tượng chi tiết không? |
| Tồn đặc biệt/quan hệ sở hữu | Tồn thuộc ai hoặc gắn với đối tượng nghiệp vụ nào? |
| Loại định giá nếu áp dụng | Những phần tồn nào có căn cứ định giá riêng? |
| Trạng thái chuyển | Đã rời nguồn nhưng chưa hoàn tất nhận ở đích không? |
| Thời điểm | Báo cáo đang xem hiện tại hay tại một ngày chốt? |

Không cộng các đơn vị khác nhau hoặc các nhóm tồn có ý nghĩa khác nhau rồi dùng tổng đó như lượng sẵn sàng xuất. Lượng có trong sổ không đồng nghĩa tất cả lượng đều đủ điều kiện sử dụng cho một nhu cầu.

### Phạm vi kế hoạch và khả năng đáp ứng

Plant/storage location là dữ kiện quan trọng nhưng không tự quyết toàn bộ cách lập kế hoạch hoặc xác nhận khả năng đáp ứng. Cần kiểm tra quy tắc MRP, MRP area nếu áp dụng, loại tồn và các phạm vi kiểm tra đang được dùng.

Nếu nghiệp vụ muốn “S002 không tính vào nguồn cung bán hàng”, phải viết yêu cầu cụ thể và kiểm thử. Không kết luận yêu cầu đã hoàn tất chỉ từ việc tạo S002.

## 9. Bài thực hành: nhận hàng rồi chuyển nội bộ trong plant

### 9.1. Điều kiện và dữ liệu

Dùng cấu trúc đã thiết lập và một bộ dữ liệu thử độc lập:

| Dữ kiện | Giá trị |
|---|---|
| Mã công ty / plant | C100 / P100 |
| Storage location nhận | S001 |
| Storage location chuyển đến | S002 |
| Vật tư / đơn vị | VT01 / chiếc |
| Tồn đầu trong phạm vi | 0 chiếc |
| Lượng nhận theo đơn mua đủ điều kiện | 60 chiếc |
| Đơn giá/giá trị định giá giả định | 100.000 VND/chiếc |
| Lượng chuyển nội bộ | 15 chiếc từ S001 sang S002 |
| Loại tồn | Tự do sử dụng, không đổi trong ca thử |

Giả định:

1. Đây là mua hàng nhập kho có định giá, không thuế, phí, ngoại tệ hoặc chênh lệch giá.
2. Giá trị nhận bằng lượng nhân đơn giá. Mức định giá đã được xác nhận là plant.
3. Không dùng split valuation, không đổi loại định giá, không có lô/tồn đặc biệt hoặc nghiệp vụ khác làm đổi giá trị.
4. Hai storage location do quản lý tồn kho cơ bản xử lý, không yêu cầu tác vụ EWM/WMS trong bài này.
5. Dùng quy trình chuyển một bước được phép trong môi trường. Các ngày và kỳ phù hợp.
6. Chưa lập hóa đơn nhà cung cấp trong phần kiểm thử này.

Nếu một điều kiện khác, cần thay kỳ vọng trước khi thực hiện; không dùng giả định để phủ nhận hành vi hợp lệ của môi trường khác.

### 9.2. Nhận 60 chiếc vào P100/S001

Từ đơn mua được lớp học chuẩn bị, kiểm tra dòng nguồn, mã công ty liên quan, VT01, plant P100, storage location S001, lượng 60 và đơn vị chiếc. Ghi nhận nhập kho theo chức năng được giao.

Sau ghi sổ, giữ số chứng từ và kiểm tra:

| Phạm vi | Lượng mong đợi |
|---|---:|
| P100/S001 | 60 chiếc |
| P100/S002 | 0 chiếc |
| Toàn P100 trong bộ dữ liệu | 60 chiếc |

Giá trị nhận là 6.000.000 VND. Bút toán minh họa theo chức năng tài khoản:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Hàng tồn kho | 6.000.000 | — |
| GR/IR — trung gian nhận hàng/nhận hóa đơn | — | 6.000.000 |

Số hiệu tài khoản và chi tiết dòng phải lấy từ thiết kế môi trường. Không tự tạo hóa đơn chỉ để số dư trung gian về không; phần này đang kiểm tra nhận hàng và quản lý tồn theo địa điểm.

### 9.3. Chuyển 15 chiếc từ S001 sang S002 trong P100

Chọn nghiệp vụ chuyển tồn nội bộ phù hợp cho một bước. Kiểm tra:

- Plant nguồn và đích đều là P100.
- Storage location nguồn S001, đích S002.
- VT01, lượng 15 chiếc, cùng loại tồn và các thuộc tính đã giả định.
- Đúng ngày nghiệp vụ và quyền thực hiện.

Sau ghi sổ, mở chứng từ vật tư và dữ liệu tồn:

```text
P100/S001 = 60 - 15 = 45 chiếc.
P100/S002 = 0 + 15 = 15 chiếc.
Tổng P100 = 45 + 15 = 60 chiếc.
```

Tổng giá trị plant vẫn là 6.000.000 VND trong bộ giả định này. Không phát sinh chi phí tiêu hao chỉ vì đưa vật tư đến khu vực có tên “Cấp phát”.

Tài liệu SAP mô tả chuyển giữa storage location trong cùng plant là cập nhật lượng hai nơi, không làm đổi tổng giá trị trong trường hợp thông thường. Cần phân biệt với chuyển giữa plant hoặc phạm vi định giá khác. [Nguồn: SAP — Transfer Postings and Stock Transfers](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9e64bd534f22b44ce10000000a174cb4.html).

Nếu có split valuation và đổi loại định giá, có thể có tác động kế toán khác; không khái quát “mọi chuyển storage location đều không có bút toán”. [Nguồn: SAP — ngoại lệ khi chuyển storage location và thay đổi loại định giá](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/a464bd534f22b44ce10000000a174cb4.html).

### 9.4. Bằng chứng tối thiểu

- Quan hệ P100 → C100 và danh sách S001/S002 trong P100.
- Dữ liệu vật tư đủ điều kiện cho ca thử.
- Chứng từ nhận 60 chiếc, tham chiếu đơn mua và bút toán liên quan.
- Chứng từ chuyển 15 chiếc, xác nhận đúng nguồn/đích.
- Báo cáo lượng trước và sau, cùng thời điểm và phạm vi lọc.
- Kết quả kiểm tra tổng giá trị plant và việc không có tác động kế toán ngoài giả định.

Không chỉ giữ ảnh tổng tồn 60 chiếc. Tổng đó có thể vẫn đúng ngay cả khi 15 chiếc bị chuyển vào sai storage location.

## 10. Phân biệt chuyển nơi lưu với tiêu hao

Một bước mở rộng độc lập trong chuỗi có thể là xuất dùng 10 chiếc từ S002 cho trung tâm chi phí CC01. Chỉ thực hiện khi bài và vai trò cho phép; đây là nghiệp vụ khác với chuyển tồn ở phần 9.

Nếu cùng giả định giá cố định 100.000 VND/chiếc:

```text
P100/S001 vẫn 45 chiếc.
P100/S002 = 15 - 10 = 5 chiếc.
Tổng tồn P100 = 50 chiếc.
Giá trị tồn = 5.000.000 VND.
Chi phí tiêu dùng phát sinh = 1.000.000 VND.
```

Bút toán minh họa:

| Tài khoản/chức năng | Nợ | Có |
|---|---:|---:|
| Chi phí tiêu dùng, gán CC01 theo thiết kế | 1.000.000 | — |
| Hàng tồn kho | — | 1.000.000 |

Phần này làm giảm tổng tồn và tạo chi phí, trong khi chuyển S001 → S002 chỉ đổi nơi theo dõi lượng. GR/IR của lần nhận ban đầu vẫn Có 6.000.000 VND nếu chưa có hóa đơn hoặc điều chỉnh khác; không giảm theo lượng đã tiêu dùng.

Trong sản xuất, xuất vật tư cho lệnh có đối tượng nhận chi phí và quy trình riêng. Không dùng trung tâm chi phí CC01 thay cho lệnh chỉ để giao dịch chạy được.

## 11. Chuyển một bước và hai bước có trạng thái khác nhau

Bài chính chọn một bước: sau ghi nhận, nguồn giảm và đích tăng trong cùng nghiệp vụ theo mô hình đó.

Nếu có nhu cầu theo dõi giai đoạn hàng đã rời nguồn nhưng chưa hoàn tất nhận, cần đánh giá quy trình hai bước hoặc loại quy trình chuyển phù hợp. Khi đó báo cáo có thể có lượng đang chuyển, và không được kết luận mất hàng chỉ vì tổng lượng tại hai storage location sử dụng chưa bằng tổng lượng trước khi gửi.

Cần chốt trước:

- Chứng từ hoặc sự kiện nào xác nhận rời nguồn.
- Ai xác nhận nhận tại đích.
- Lượng đang chuyển được theo dõi ở đâu và bằng khóa nào.
- Chênh lệch giao/nhận và hủy được xử lý thế nào.
- Báo cáo tổng hợp có bao gồm lượng đang chuyển đúng một lần không.

Không thực hiện bước nhận thứ hai cho một nghiệp vụ một bước đã hoàn tất nếu điều đó tạo thêm lượng ngoài thiết kế. Phải xem trạng thái và chứng từ nguồn trước khi lặp thao tác.

## 12. Tác động đến các phân hệ liên quan

| Phạm vi | Điểm cần kiểm tra khi thêm plant/storage location |
|---|---|
| Mua hàng | Dòng mua nhận vào đâu, mặc định tổ chức nào, dữ liệu nguồn mua có phù hợp không? |
| Bán hàng | Nguồn giao và kiểm tra khả năng đáp ứng dùng phạm vi nào? |
| Sản xuất | Vật tư cấp phát và thành phẩm nhập vào đâu, đối tượng chi phí nào liên quan? |
| Tài chính | Plant thuộc mã công ty nào, mức định giá và xác định tài khoản đã đúng chưa? |
| Kiểm soát chi phí | Khi nào thực sự tiêu hao, chi phí vào đối tượng nào? |
| Kho/EWM/WMS | Có cần ánh xạ tổ chức, bin và tác vụ chuyển/nhận không? |
| Kiểm kê | Phân chia chứng từ kiểm kê và phạm vi đếm theo địa điểm ra sao? |
| Tích hợp/báo cáo | Khóa plant/storage location có giữ đủ, nguồn dữ liệu có cập nhật không? |

Tạo thêm tổ chức không tự mở rộng dữ liệu chủ, quyền, giao diện hoặc báo cáo. Functional cần kiểm tra từng nơi sử dụng theo phạm vi thực tế.

## 13. Những lỗi cấu trúc và cách điều tra

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Storage location tồn tại nhưng không dùng được ở plant | Có đúng tổ hợp plant/storage location không? |
| Vật tư dùng được ở P200 nhưng lỗi tại P100 | Dữ liệu và thuộc tính vật tư đã đủ ở P100 chưa? |
| Nhận hàng vào sai company code | Quan hệ plant–company code và plant trên chứng từ nguồn |
| Tổng tồn plant đúng nhưng kho chi tiết sai | Nguồn/đích storage location và lịch sử chuyển |
| Chuyển nội bộ phát sinh bút toán ngoài kỳ vọng | Có đổi plant, phạm vi định giá, loại định giá hoặc nghiệp vụ khác không? |
| Hàng ở kho “cách ly” vẫn được dùng | Có kiểm soát bằng trạng thái tồn/quy tắc phù hợp chưa? |
| Báo cáo gộp nhầm S001 của hai plant | Có bỏ plant khỏi khóa hoặc nhóm dữ liệu không? |
| Lượng tại nguồn và đích chưa khớp | Có quy trình hai bước, lượng đang chuyển hoặc khác thời điểm không? |
| Đã cấu hình nhưng giao dịch không chạy | Kiểm tra dữ liệu chủ, quyền, kỳ, tài khoản và liên kết quy trình |

Khi điều tra, lấy chứng từ vật tư cụ thể và dữ liệu trước/sau cùng phạm vi. Không thay đổi cấu trúc tổ chức để làm một giao dịch sai dữ liệu trở nên hợp lệ.

## 14. Bài tập tự thực hành

Dùng một bộ dữ liệu độc lập:

- Plant P300 thuộc C100; storage location A001 và A002.
- Vật tư VT02, tồn đầu bằng không.
- Nhận vào A001: 100 kg, giá trị 3.000.000 VND.
- Chuyển một bước 25 kg từ A001 sang A002 trong P300.
- Không có split valuation, đổi loại tồn, giá hoặc nghiệp vụ khác.
- Chưa có hóa đơn nhà cung cấp.

Trước khi xem phần đối chiếu, hãy:

1. Nêu cấu trúc tổ chức và khóa cần dùng để phân biệt A001 của P300 với A001 ở plant khác.
2. Tính lượng tại từng storage location, tổng plant và giá trị toàn plant sau chuyển.
3. Giải thích vì sao chuyển này không tự tạo chi phí tiêu hao.
4. Nếu xuất dùng thêm 10 kg từ A002 cho một đối tượng chi phí hợp lệ, tính tồn và chi phí theo giả định giá 30.000 VND/kg.
5. Đặt tên A002 là “Không dùng” có tự ngăn xuất vật tư không?

### Tự đối chiếu

Khóa tổ chức cần giữ plant cùng storage location: P300/A001 và P300/A002. Chỉ lưu A001 có thể gộp sai địa điểm giữa nhiều plant.

Sau chuyển:

```text
A001 = 100 - 25 = 75 kg.
A002 = 25 kg.
Tổng P300 = 100 kg.
Giá trị P300 = 3.000.000 VND.
```

Đây là đổi nơi theo dõi lượng trong cùng plant, không phải tiêu dùng. Theo giả định không đổi căn cứ định giá, tổng giá trị giữ nguyên.

Sau bước xuất dùng thêm 10 kg:

```text
A001 = 75 kg.
A002 = 25 - 10 = 15 kg.
Tổng P300 = 90 kg.
Giá trị tồn = 90 × 30.000 = 2.700.000 VND.
Chi phí phát sinh = 10 × 30.000 = 300.000 VND.
```

Tên “Không dùng” không tạo kiểm soát sử dụng. Cần xác định yêu cầu chặn cụ thể và thiết kế đúng trạng thái tồn, quyền, quy tắc cùng luồng giải phóng hàng có liên quan.

## 15. Tiêu chí xác nhận thiết lập hoàn tất

Plant và storage location không chỉ cần xuất hiện trong danh sách cấu hình. Cần xác nhận plant gắn đúng mã công ty, các storage location thuộc đúng plant, vật tư đủ dữ liệu và quy trình mẫu có thể thực hiện.

Bằng chứng hoàn tất là lượng đi vào đúng nơi, chuyển đúng nguồn/đích, tổng lượng và giá trị khớp kỳ vọng, đồng thời tác động kế toán hoặc chi phí xuất hiện đúng sự kiện. Khi cấu trúc tổ chức và kết quả giao dịch nối được với nhau như vậy, functional mới có cơ sở xác nhận phạm vi quản lý tồn kho đáp ứng yêu cầu.