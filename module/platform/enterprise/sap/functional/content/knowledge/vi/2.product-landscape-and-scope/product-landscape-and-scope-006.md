# Nhận diện thay đổi mô hình dữ liệu hoặc quy trình khi chuyển nền tảng

Chuyển nền tảng ERP không chỉ là đưa dữ liệu từ nơi cũ sang nơi mới. Cùng một mã, một trường hoặc một tên quy trình có thể mang phạm vi và cách xử lý khác nhau. Nếu chỉ kiểm tra “đã nạp đủ số dòng”, doanh nghiệp vẫn có thể gặp sai công nợ, sai tồn kho, thiếu đối tượng chi phí hoặc không tiếp tục được chứng từ đang mở.

Trong vai trò SAP functional, bạn cần xác định điều gì phải được giữ nguyên về ý nghĩa nghiệp vụ, điều gì phải ánh xạ lại theo nền tảng đích và điều gì cần thiết kế lại trong quy trình. Kết quả phải nối được dữ liệu chủ, chứng từ vận hành và bút toán giữa tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics.

Bài học dùng tình huống chuyển một đơn mua còn mở sang một hệ thống đích mới. Các số liệu và phương án xử lý là giả định học tập; chúng không phải hướng dẫn nạp dữ liệu bằng một đối tượng migration cụ thể.

## 1. Xác định đang thực hiện loại chuyển đổi nào

Cụm từ “chuyển sang S/4HANA” chưa xác định đủ cách xử lý dữ liệu và quy trình.

| Loại chuyển đổi ở mức khái niệm | Điểm cần nhận diện | Không được tự suy |
|---|---|---|
| Chuyển đổi hệ thống hiện hữu theo đường chuyển đổi được hỗ trợ | Điều kiện hệ thống nguồn, phiên bản đích, các thay đổi bắt buộc và kiểm tra tính nhất quán | Mọi dữ liệu và chương trình cũ sẽ tiếp tục hoạt động không cần sửa |
| Triển khai mới và di chuyển dữ liệu được chọn | Phạm vi dữ liệu chủ, số dư, khoản mở và chứng từ được đưa sang | Toàn bộ lịch sử chứng từ sẽ tự được tái tạo |
| Chuyển dữ liệu có chọn lọc | Phạm vi chọn lọc, công cụ, quy tắc biến đổi và bằng chứng tính nhất quán | Đây chỉ là đổi tên cho một lần nạp dữ liệu thông thường |
| Chuyển sản phẩm, chẳng hạn Business One sang S/4HANA | Mô hình tổ chức, dữ liệu, quy trình và khả năng công cụ đích | Đây là nâng cấp tại chỗ giữa hai phiên bản của cùng một sản phẩm |
| Thay lựa chọn triển khai hoặc phạm vi ứng dụng | Điều kiện quy trình, mở rộng, tích hợp và quản trị của môi trường đích | Mọi cách cấu hình hoặc chương trình hiện tại đều được phép dùng tiếp |

Loại chuyển đổi phải được xác nhận từ phương án dự án và điều kiện được hỗ trợ. Không chọn công cụ chỉ từ tên sản phẩm đích rồi suy ngược rằng mọi đối tượng nguồn đều có thể mang sang.

Với chuyển đổi SAP ERP sang S/4HANA, tài liệu SAP yêu cầu xem xét các simplification item liên quan để hiểu tác động đến hệ thống, quy trình và mã tùy chỉnh. Các kiểm tra kỹ thuật là đầu vào quan trọng cho functional, nhưng không thay thế kiểm thử nghiệp vụ của doanh nghiệp. [Nguồn: Conversion Guide SAP S/4HANA 2025](https://help.sap.com/doc/2b87656c4eee4284a5eb8976c0fe88fc/2025/en-US/CONV_OP2025.pdf).

## 2. Phân biệt mô hình dữ liệu và nơi lưu dữ liệu

Mô hình dữ liệu không chỉ là danh sách bảng kỹ thuật. Nó mô tả các đối tượng, thuộc tính, phạm vi, quan hệ và điều kiện hợp lệ.

Ví dụ một nhà cung cấp có thể cần:

- Danh tính chung của đối tác.
- Vai trò nhà cung cấp và các vai trò khác nếu có.
- Thông tin theo phạm vi kế toán.
- Thông tin theo phạm vi mua hàng.
- Địa chỉ, điều kiện thanh toán và quan hệ tham chiếu.

Ngay cả khi hai nền tảng đều có trường “mã nhà cung cấp”, cách tổ chức những phần trên có thể khác. Một bản ghi nguồn có thể cần nhiều phần dữ liệu ở đích; nhiều bản ghi nguồn cũng có thể phải được xem xét như cùng một đối tác thực tế.

Nơi lưu kỹ thuật thay đổi là một dấu hiệu cần kiểm tra báo cáo và tích hợp. Tuy nhiên, mục tiêu functional trước hết là giữ đúng ý nghĩa nghiệp vụ, không phải làm cho số bảng hoặc số dòng hai bên giống nhau.

### 2.1. Sáu chiều cần so sánh

| Chiều | Câu hỏi nhận diện thay đổi |
|---|---|
| Đối tượng | Một đối tượng nguồn tương ứng đối tượng nào ở đích? Có tách/gộp không? |
| Phạm vi | Thuộc tính nằm ở cấp toàn cục, công ty, nhà máy, tổ chức mua hay cấp khác? |
| Khóa và quan hệ | Định danh nào là duy nhất? Khóa tham chiếu nào thay đổi? |
| Giá trị và quy tắc | Mã giá trị, đơn vị, dấu tiền, số thập phân hoặc trường bắt buộc có khác không? |
| Thời điểm và trạng thái | Có lưu hiệu lực, lịch sử, trạng thái phê duyệt hoặc trạng thái hủy khác nhau không? |
| Hành vi | Khi tạo/sửa/ghi sổ, dữ liệu được sao chép, xác định lại hay kiểm tra thế nào? |

Một file nạp thành công chỉ chứng minh nó vượt qua các kiểm tra của lần nạp đó. Không tự chứng minh đủ sáu chiều trên.

## 3. Một số thay đổi điển hình cần hiểu đúng bối cảnh

### 3.1. Business Partner khi chuyển SAP ERP sang S/4HANA

Trong bối cảnh chuyển đổi SAP ERP sang S/4HANA, SAP mô tả Business Partner là đối tượng dẫn đầu khi tạo dữ liệu khách hàng hoặc nhà cung cấp, cùng các yêu cầu Customer/Supplier Integration, thường được gọi là CVI. Đây là thay đổi cần chuẩn bị về dữ liệu và ánh xạ, không chỉ đổi tên màn hình. [Nguồn: SAP — Business Partner Approach](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/25b46c8241fd4852bf7876d87bed8fd0.html).

Functional cần xem vai trò, phạm vi dữ liệu, trường bắt buộc, địa chỉ, số định danh và quan hệ khách hàng/nhà cung cấp. Không gộp hai bản ghi chỉ vì tên giống nhau; cũng không giữ hai bản ghi trùng chỉ vì mã nguồn khác nhau. Cần tiêu chí định danh thực thể và quyết định dữ liệu có người sở hữu.

Nếu nguồn là Business One, việc cùng dùng từ “Business Partner” không chứng minh mô hình nguồn và đích giống nhau. Vẫn phải ánh xạ loại đối tác, vai trò, phạm vi kế toán và các quan hệ theo thiết kế đích. Không áp nguyên quy trình CVI dành cho một bối cảnh chuyển đổi khác.

### 3.2. Universal Journal và báo cáo tài chính/chi phí

SAP S/4HANA sử dụng Universal Journal, với ACDOCA là cấu trúc dòng dữ liệu thực tế có vai trò tích hợp các thành phần kế toán liên quan. Điều này ảnh hưởng đến cách đọc dữ liệu, chiều phân tích và các báo cáo hoặc trích xuất cũ. [Nguồn: SAP Learning — Universal Journal và thực hành triển khai](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/common-practices-for-implementing-sap-s-4hana).

Không suy rằng mọi dữ liệu nghiệp vụ đều chuyển vào một bảng hoặc mọi bảng khác đã không còn vai trò. Không chỉ thay tên bảng trong truy vấn cũ rồi coi báo cáo đã được chuyển đổi xong.

Functional cần xác định cùng một chỉ tiêu ở đích được đọc theo sổ nào, loại tiền nào, đối tượng chi phí nào và nguồn dữ liệu nào được phép sử dụng. Nếu một báo cáo hiển thị nhiều loại tiền hoặc sổ, cộng trực tiếp các dòng đó có thể làm nhân đôi hoặc trộn các đại lượng không thể cộng.

### 3.3. Quy trình và mã giao dịch không phải quan hệ một-một

Một thao tác cũ có thể được thay bằng nhiều bước hoặc một ứng dụng khác. Có thể có thay đổi về vai trò người dùng, phê duyệt, loại dữ liệu đầu vào hoặc cách xử lý ngoại lệ.

Khi kiểm tra thay đổi, hỏi “người dùng cần đạt kết quả gì?” trước khi hỏi “mã giao dịch cũ ở đâu?”. Kết quả nghiệp vụ có thể được giữ bằng một đường đi khác; cũng có thể một đường đi cũ không còn thuộc phạm vi đích.

## 4. Lập danh mục dữ liệu và quy trình bị ảnh hưởng

Bắt đầu từ chuỗi nghiệp vụ cụ thể, thay vì liệt kê toàn bộ hệ thống.

| Nhóm | Nội dung cần khảo sát | Tác động nếu bỏ sót |
|---|---|---|
| Tổ chức | Công ty, nhà máy, kho, tổ chức mua/bán và quan hệ | Dữ liệu hợp lệ nhưng nằm sai phạm vi sử dụng |
| Đối tác | Khách hàng, nhà cung cấp, vai trò, địa chỉ | Không tạo được chứng từ hoặc ghi sai đối tác |
| Vật tư | Đơn vị, quy đổi, thông tin định giá và sử dụng | Sai lượng tồn, nguồn cung hoặc giá trị |
| Tài khoản và chi phí | Tài khoản, đối tượng chi phí, phân bổ và chiều phân tích | Sai báo cáo hoặc mất truy vết chi phí |
| Chứng từ mở | Đơn mua/bán, nhận một phần, hóa đơn chưa hoàn tất | Không tiếp tục được quy trình hoặc thực hiện hai lần |
| Số dư và khoản mở | Tồn kho, công nợ, tài sản và các số dư có phạm vi | Thiếu hoặc ghi trùng tài sản/nợ phải trả |
| Tích hợp | Khóa, trạng thái, đơn vị và thông điệp | Gửi lại sai, mất liên kết hoặc xử lý trùng |
| Báo cáo và lịch sử | Chỉ tiêu, nguồn, truy cập dữ liệu cũ | Có tổng tiền nhưng không giải thích được nguồn |

Mỗi đối tượng cần có người xác nhận ý nghĩa nghiệp vụ và người phụ trách cách thực hiện. Nếu một báo cáo hoặc giao diện tự phát chưa có chủ sở hữu, đó là điểm cần làm rõ trong phạm vi chuyển đổi.

## 5. Ánh xạ theo ý nghĩa, không chỉ theo tên cột

Một bảng ánh xạ tối thiểu nên có:

```text
Đối tượng và khóa nguồn:
Ý nghĩa trường nguồn:
Phạm vi và thời điểm có hiệu lực:
Đối tượng/trường đích:
Quy tắc chuyển đổi:
Giá trị mặc định nếu có và căn cứ:
Điều kiện từ chối hoặc chuyển xử lý:
Cách đối chiếu và người xác nhận:
```

### 5.1. Phân biệt các kiểu ánh xạ

| Kiểu | Ví dụ | Điều cần kiểm chứng |
|---|---|---|
| Giữ nguyên ý nghĩa | Mã tham chiếu nguồn được lưu để tra cứu | Không bị cắt, mất số đầu hoặc thay đổi tính duy nhất |
| Đổi danh mục | Mã điều kiện thanh toán nguồn sang mã đích | Số ngày, mốc tính và chiết khấu có cùng ý nghĩa không? |
| Quy đổi đại lượng | Thùng sang chiếc | Tỷ lệ, độ chính xác và làm tròn |
| Tách phạm vi | Một dữ liệu chung nguồn thành phần chung và phần theo công ty ở đích | Không thiếu phần bắt buộc hoặc dùng sai công ty |
| Gộp có quyết định | Nhiều mã nguồn thuộc cùng một thực thể | Có tiêu chí định danh, phê duyệt và truy vết từng mã nguồn |
| Không đưa sang | Lịch sử đã hoàn tất được lưu để tra cứu ở nơi khác | Người dùng vẫn truy cập và giải thích được số liệu |

Một trường bắt buộc ở đích không được lấp bằng giá trị bất kỳ chỉ để file qua kiểm tra. Giá trị mặc định có thể làm sai điều kiện thanh toán, tài khoản hoặc đối tượng chi phí. Cần một quy tắc được nghiệp vụ chấp thuận và cách phát hiện các bản ghi chưa thể ánh xạ.

### 5.2. Giữ bảng liên kết định danh

Khi mã đích khác mã nguồn, cần giữ liên kết giữa hệ thống nguồn, loại đối tượng, khóa nguồn và khóa đích. Bổ sung phạm vi tổ chức, số dòng hoặc năm khi cần để khóa là duy nhất.

Không dùng một bảng chỉ có “mã cũ/mã mới” cho mọi loại đối tượng. Cùng một chuỗi mã có thể xuất hiện ở nhiều công ty hoặc nhiều loại chứng từ.

## 6. Tình huống: chuyển đơn mua còn mở mà không ghi trùng số dư

### 6.1. Dữ kiện trước thời điểm chốt chuyển đổi

Doanh nghiệp triển khai một hệ thống ERP đích mới. Thiết kế giả định chọn đưa số dư cần thiết và phần nghĩa vụ mua còn lại sang đích; lịch sử đã hoàn tất được tra cứu ở nguồn lưu trữ được quản lý.

| Dữ kiện | Giá trị |
|---|---|
| Công ty / nhà máy / kho | C100 / P01 / K01 |
| Vật tư / nhà cung cấp | VT01 / NCC01 |
| Đơn vị / tiền tệ | Chiếc / VND |
| Đơn mua nguồn PO01, dòng 10 | 100 chiếc × 100.000 VND = 10.000.000 VND |
| Đã nhận trước chuyển đổi | 40 chiếc, giá trị 4.000.000 VND |
| Đã lập hóa đơn trước chuyển đổi | 40 chiếc, giá trị 4.000.000 VND |
| Đã thanh toán | Chưa thanh toán |
| Phần chưa nhận và chưa lập hóa đơn | 60 chiếc, giá trị 6.000.000 VND |

Giả định riêng cho bài:

1. Đây là mua hàng nhập kho có định giá; giá trị nhận bằng lượng nhân đơn giá.
2. Không có thuế, vận chuyển, ngoại tệ, chênh lệch giá, xuất dùng, tồn đầu hoặc nghiệp vụ khác trong phạm vi.
3. Phần 40 chiếc đã nhận và hóa đơn khớp hoàn toàn; GR/IR của phần đã thực hiện bằng không.
4. Chưa có thanh toán nên khoản phải trả 4.000.000 VND vẫn mở.
5. Phần 60 chiếc được tiếp tục trên một chứng từ mua ở đích có liên kết đến PO01/dòng 10. Cách tạo chứng từ phải được xác nhận bằng công cụ và phiên bản thực tế.
6. Bộ số chỉ mô tả các khoản liên quan của tình huống, không phải toàn bộ bảng cân đối của doanh nghiệp.

Tình huống này không khẳng định công cụ migration hỗ trợ sao chép nguyên lịch sử một đơn mua đã nhận một phần. Việc đưa phần còn lại sang một chứng từ đích là quyết định nghiệp vụ cần thiết kế và kiểm tra riêng.

### 6.2. Xác định trạng thái kinh tế cần giữ

Tại thời điểm chốt, doanh nghiệp có:

```text
Tồn kho: 40 chiếc, giá trị 4.000.000 VND.
Phải trả NCC01: Có 4.000.000 VND, chưa thanh toán.
GR/IR từ phần đã thực hiện: 0 VND.
Nghĩa vụ mua còn lại: 60 chiếc, giá trị 6.000.000 VND.
```

Nghĩa vụ mua còn lại không phải một khoản công nợ đã ghi sổ. Không ghi thêm phải trả 6.000.000 VND chỉ vì đã tạo chứng từ mua tiếp tục ở đích.

Cũng không ghi nhận lại 40 chiếc đã nhận bằng một lần nhận hàng nghiệp vụ mới nếu số dư tồn kho đã được đưa sang. Làm vậy có thể tăng tồn và giá trị lần hai.

### 6.3. Bảng xử lý từng đối tượng

| Đối tượng | Định hướng trong thiết kế giả định | Kiểm tra cần có |
|---|---|---|
| NCC01 | Tạo đối tượng nhà cung cấp/đối tác phù hợp ở đích | Vai trò, phạm vi công ty, điều kiện sử dụng và khóa liên kết |
| VT01 | Tạo dữ liệu vật tư theo mô hình đích | Đơn vị, quy đổi, phạm vi và thuộc tính định giá |
| Tồn 40 chiếc | Đưa sang như tồn đầu theo phương án được hỗ trợ | Lượng và giá trị chỉ được ghi nhận một lần |
| Khoản phải trả 4.000.000 | Đưa khoản mở đúng nhà cung cấp theo phương án phù hợp | Số tiền, ngày đến hạn, tham chiếu và khả năng thanh toán |
| Phần mua còn lại 60 chiếc | Tạo đối tượng có thể tiếp tục nhận/lập hóa đơn ở đích | Đúng lượng còn lại, giá và quan hệ với nguồn |
| Lịch sử 40 chiếc | Giữ khả năng tra cứu và liên hệ với số dư | Không tái tạo thành nghiệp vụ mới làm tăng số dư |

Các bước nạp tồn, công nợ và sổ cái có thể dùng các đối tượng chuyển đổi cùng tài khoản trung gian riêng. Bảng trên quy định **kết quả kinh tế**, không hướng dẫn ghi trực tiếp vào tài khoản hoặc bỏ qua quy trình công cụ.

Đặc biệt, chi tiết công nợ nhà cung cấp và tài khoản tổng hợp liên quan trên sổ cái không phải hai khoản nợ độc lập. Phương án di chuyển phải quy định cách đối chiếu và tránh nạp trùng.

### 6.4. Kiểm thử tiếp tục quy trình ở đích

Sau khi xác nhận trạng thái đầu đích đúng, nhận nốt 60 chiếc và lập hóa đơn cho 60 chiếc cùng giá:

| Bước mới | Tác động minh họa |
|---|---|
| Nhận 60 chiếc | Nợ hàng tồn 6.000.000; Có GR/IR 6.000.000 |
| Hóa đơn 60 chiếc | Nợ GR/IR 6.000.000; Có phải trả 6.000.000 |

Kết quả cuối, chưa thanh toán và chưa xuất kho:

```text
Tổng tồn = 40 + 60 = 100 chiếc.
Tổng giá trị tồn = 4.000.000 + 6.000.000 = 10.000.000 VND.
Tổng phải trả = 4.000.000 + 6.000.000 = Có 10.000.000 VND.
GR/IR của chuỗi sau khi khớp đủ = 0 VND.
Phần mua chưa thực hiện = 0 chiếc.
```

Đây là phép kiểm tra quan trọng: dữ liệu mở đã nạp được chưa đủ; phải chứng minh doanh nghiệp có thể tiếp tục quy trình mà không làm sai số dư đã chuyển.

### 6.5. Những lỗi có thể tìm thấy bằng bộ số

| Lỗi | Dấu hiệu sau khi tiếp tục quy trình |
|---|---|
| Đưa nguyên 100 chiếc thành lượng còn nhận ở đích | Có thể nhận thêm quá phần 60 chiếc; nghĩa vụ bị trình bày sai |
| Nạp tồn 40 chiếc rồi ghi nhận lại lần nhận cũ | Tồn đầu bị tăng hai lần |
| Nạp khoản mở và nạp cùng giá trị công nợ thêm lần nữa | Công nợ không còn khớp nghĩa vụ thực tế |
| Không giữ tham chiếu nguồn | Có số tiền đúng nhưng khó chứng minh khoản nào đã hoàn tất hoặc còn mở |
| Ánh xạ sai đơn vị | Số “60” được hiểu sai thành thùng thay vì chiếc |
| Bỏ ngày đến hạn hoặc điều kiện thanh toán | Số dư đúng nhưng kế hoạch thanh toán sai |

## 7. Khi có nhận hàng chưa hóa đơn: không dùng lại máy móc phương án trên

Thay một dữ kiện: trước chuyển đổi đã nhận 40 chiếc nhưng chưa có hóa đơn. Khi đó trong mô hình bài:

```text
Tồn kho = 40 chiếc, giá trị 4.000.000 VND.
GR/IR = Có 4.000.000 VND.
Chưa có công nợ phải trả từ hóa đơn.
```

Đây là một nhánh tình huống khác, không cộng với nhánh phần 6. Phương án chuyển đổi phải giải quyết đồng thời giá trị đã nhận và quyền tiếp tục ghi nhận hóa đơn cho phần đã nhận.

Không được chỉ mang 60 chiếc còn nhận sang rồi bỏ quan hệ với 40 chiếc chờ hóa đơn. Cũng không được ghi nhận thêm một lần nhận 40 chiếc chỉ để hệ thống cho lập hóa đơn nếu điều đó làm tăng tồn lần hai.

Giới hạn công cụ cần kiểm tra theo đúng đối tượng và phiên bản. Chẳng hạn, tài liệu SAP cho một đối tượng di chuyển số dư sổ cái nêu điều kiện về GR/IR và liên hệ với đối tượng đơn mua mở; điều này cho thấy không thể giả định mọi trạng thái đơn mua đều được cùng một đường nạp hỗ trợ. [Nguồn: SAP — FI G/L account balance and open/line item, phiên bản tài liệu 2025.001](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/fe27b4c6a02546d98bece37b89712d00.html?locale=en-US&state=PRODUCTION&version=2025.001).

Functional cần đưa nhánh này thành vấn đề thiết kế có người phụ trách: công cụ hỗ trợ gì, có cần xử lý các giao dịch đang dở ở nguồn trước mốc chốt không, và nếu tiếp tục ở đích thì giữ quan hệ cùng số dư thế nào. Khi chưa có phương án được kiểm chứng, không đánh dấu nhánh đã sẵn sàng chỉ vì file đơn mua đã nạp thành công.

## 8. Nhận diện thay đổi quy trình qua trạng thái và trách nhiệm

So sánh hai quy trình bằng đầu vào, sự kiện và kết quả, thay vì chỉ so tên màn hình.

| Bước | Cần so ở nguồn và đích |
|---|---|
| Tạo dữ liệu chủ | Ai tạo, trường bắt buộc, phạm vi và cách phê duyệt |
| Tạo chứng từ | Điều kiện trước, nguồn dữ liệu mặc định và kiểm tra hợp lệ |
| Phê duyệt | Ngưỡng, người duyệt, thay đổi nào phải duyệt lại |
| Thực hiện vật lý | Xác nhận ở ERP hay ứng dụng khác, đơn vị và thời điểm |
| Ghi sổ | Khi nào tạo tác động tài chính, chi phí và lượng |
| Sửa/hủy | Trạng thái được phép, chứng từ bù trừ và quyền liên quan |
| Xử lý lỗi | Ai phát hiện, ai sửa, ai gửi lại và cách chống trùng |
| Báo cáo | Định nghĩa chỉ tiêu, độ trễ, phạm vi và khóa truy vết |

Một thay đổi có thể là bắt buộc do mô hình đích, lựa chọn thiết kế của doanh nghiệp hoặc một cải tiến bổ sung. Ghi rõ nguồn của thay đổi để tránh coi mọi mong muốn mới là điều kiện bắt buộc của nền tảng.

Ví dụ, chuyển thao tác xác nhận kho sang WMS là quyết định kiến trúc nếu dự án lựa chọn. Nó không tự phát sinh chỉ vì ERP đổi phiên bản. Tuy nhiên, một khi đã chọn, phải đánh giá giao tiếp, quyền, trạng thái và trách nhiệm xử lý lỗi.

## 9. Kiểm tra liên phân hệ theo những đại lượng phải được bảo toàn

Không phải mọi trường đều cần giữ nguyên, nhưng các quan hệ kinh tế và vận hành phải giải thích được.

| Phân hệ/phạm vi | Đại lượng hoặc quan hệ cần kiểm tra |
|---|---|
| Mua hàng | Lượng đã thực hiện, lượng còn mở, giá, đối tác và điều kiện tiếp tục |
| Kho/logistics | Lượng theo vật tư, vị trí và các thuộc tính theo dõi có phạm vi; đơn vị và giá trị |
| Bán hàng | Phần đã giao, chưa giao, đã lập hóa đơn và phải thu tương ứng |
| Sản xuất | Lệnh còn mở, lượng và chi phí đã phát sinh, phần còn thực hiện cùng trạng thái |
| Tài chính | Số dư, khoản mở, ngày đến hạn, tiền tệ và quan hệ với chứng từ nguồn |
| Kiểm soát chi phí | Chi phí theo đối tượng, kỳ, tài khoản và quy tắc phân bổ/kết chuyển áp dụng |

Với lệnh sản xuất đang dở, không chỉ đưa lượng còn sản xuất sang rồi bỏ chi phí hoặc vật tư đã cấp phát. Cần xác định trạng thái kinh tế của lệnh, phương án xử lý phần dở dang và khả năng tiếp tục ở đích. Cách xử lý phụ thuộc quy trình và công cụ, không có một công thức chung cho mọi lệnh.

Với bán hàng, không tạo lại toàn bộ lượng đơn nếu một phần đã giao hoặc lập hóa đơn ở nguồn. Phải xác định phần nào là lịch sử, phần nào còn nghĩa vụ và phần nào đã là khoản phải thu.

## 10. Báo cáo và tích hợp cũng phải được chuyển đổi về ý nghĩa

Một báo cáo nguồn có thể dựa vào bảng, trường hoặc mã trạng thái không còn tương ứng trực tiếp ở đích. Functional cần xác định lại chỉ tiêu bằng ngôn ngữ nghiệp vụ.

Ví dụ “đơn mua còn mở” có thể là còn lượng nhận, còn lượng hóa đơn hoặc chưa đóng một trạng thái nhất định. Nếu nguồn và đích dùng định nghĩa khác nhau, số dòng chênh lệch chưa đủ chứng minh mất dữ liệu.

Đối với giao tiếp, kiểm tra:

- Mã đối tượng và khóa tham chiếu thay đổi thế nào.
- Đơn vị, tiền tệ, độ chính xác và dấu lượng/giá trị có khác không.
- Trạng thái “đã tiếp nhận” có được phân biệt với “đã ghi sổ” không.
- Thông điệp còn trong hàng đợi tại mốc chốt sẽ gửi đến đâu.
- Cách ngăn cùng một sự kiện bị xử lý ở cả nguồn và đích.
- Sửa/hủy sau chuyển đổi tham chiếu chứng từ cũ như thế nào.

Một thông điệp nguồn đã gửi nhưng chưa được xác nhận là một đối tượng đang dở cần xử lý trong kế hoạch chốt chuyển đổi. Không chỉ chuyển dữ liệu ERP rồi bỏ trạng thái tích hợp.

## 11. Thiết kế kiểm thử trước khi chốt phương án

Kiểm thử nên có ba lớp gắn với mục đích rõ ràng:

1. **Dữ liệu đã chuyển:** đối tượng hợp lệ, ánh xạ đúng, đủ thuộc tính và khóa.
2. **Số dư tại thời điểm chốt:** lượng, giá trị, khoản mở và các chiều được đối chiếu nhất quán.
3. **Quy trình tiếp tục:** thực hiện bước tiếp theo, sửa/hủy hoặc thanh toán và kiểm tra kết quả.

Các ca tối thiểu cho tình huống phần 6:

| Ca | Kiểm tra |
|---|---|
| T01 | Tồn đầu 40 chiếc và giá trị 4.000.000 VND chỉ xuất hiện một lần |
| T02 | Khoản phải trả 4.000.000 VND gắn đúng NCC01, ngày đến hạn và tham chiếu |
| T03 | Chứng từ mua đích còn 60 chiếc, không phải 100 chiếc |
| T04 | Nhận và lập hóa đơn thêm 60 chiếc cho ra tổng cuối 100 chiếc và phải trả 10.000.000 VND |
| T05 | Tra được chứng từ đích từ khóa PO01/dòng 10 của nguồn |
| T06 | Gửi lại dữ liệu hoặc sự kiện đã xử lý không tạo thêm số dư/chứng từ trái thiết kế |
| T07 | Thanh toán khoản mở chuyển sang tác động đúng khoản phải trả và tiền theo thiết kế |

T07 cần bộ dữ liệu và kỳ vọng riêng cho thanh toán; không suy đã kiểm xong chỉ vì hóa đơn được nhìn thấy.

Khi kết quả khác kỳ vọng, phân biệt lỗi dữ liệu nguồn, lỗi ánh xạ, giới hạn công cụ, thiếu cấu hình hoặc thiết kế quy trình chưa đúng. Nhóm nguyên nhân quyết định cách sửa và phạm vi phải kiểm lại.

## 12. Ghi nhận khoảng trống và quyết định

Một bản ghi thay đổi nên đủ để người khác đánh giá mà không đọc toàn bộ lịch sử trao đổi.

```text
Mã thay đổi/khoảng trống:
Đối tượng hoặc bước quy trình:
Hành vi/ý nghĩa tại nguồn:
Hành vi/ý nghĩa tại đích:
Loại khác biệt và căn cứ:
Dữ liệu, chứng từ, số dư và giao tiếp bị ảnh hưởng:
Phương án được chọn và người xác nhận:
Điều kiện chuyển đổi:
Ca kiểm thử cùng bằng chứng:
Điểm còn mở:
```

Không dùng “theo chuẩn đích” thay cho một quyết định cụ thể. Phải giải thích chuẩn nào đang được áp dụng, có đáp ứng yêu cầu không và các bước vận hành sẽ thay đổi ra sao.

Đối với khác biệt chưa có bằng chứng, ghi là chưa xác nhận. Đối với một đối tượng công cụ không hỗ trợ, cần nêu chính xác loại đối tượng, trạng thái nghiệp vụ và phiên bản, thay vì kết luận chung “không thể chuyển dữ liệu”.

## 13. Bài tập tự thực hành

Dùng một bộ dữ liệu độc lập với phần 6:

- Đơn mua nguồn PO02: 200 chiếc, giá 80.000 VND/chiếc.
- Đã nhận và lập hóa đơn 120 chiếc, chưa thanh toán.
- Không có thuế, phí, ngoại tệ, chênh lệch giá, xuất dùng hoặc nghiệp vụ khác.
- Thiết kế giả định chuyển tồn, khoản phải trả còn mở và phần nghĩa vụ mua chưa thực hiện sang hệ thống mới; lịch sử được lưu để tra cứu.

Trước khi xem phần đối chiếu, hãy:

1. Tính trạng thái tồn, công nợ, GR/IR và phần mua còn lại tại mốc chốt.
2. Chọn các đối tượng cần đưa sang và dữ liệu lịch sử cần liên kết.
3. Tính kết quả cuối nếu nhận và lập hóa đơn nốt phần còn lại tại đích.
4. Nêu hậu quả nếu tạo đơn đích còn nhận nguyên 200 chiếc.
5. Nêu thông tin cần đánh giá lại nếu 120 chiếc đã nhận nhưng chưa có hóa đơn.

### Tự đối chiếu

```text
Đã nhận và lập hóa đơn = 120 × 80.000 = 9.600.000 VND.
Tồn tại mốc chốt = 120 chiếc, giá trị 9.600.000 VND.
Phải trả chưa thanh toán = Có 9.600.000 VND.
GR/IR của phần đã khớp = 0 VND.

Phần mua còn lại = 200 - 120 = 80 chiếc.
Giá trị còn lại = 80 × 80.000 = 6.400.000 VND.
```

Cần dữ liệu vật tư/nhà cung cấp phù hợp mô hình đích, tồn đầu, khoản phải trả mở và đối tượng tiếp tục mua 80 chiếc, cùng khóa liên kết lịch sử. Cách nạp phải theo công cụ và thiết kế đã kiểm chứng, tránh cộng chi tiết công nợ với số dư tổng hợp như hai khoản độc lập.

Sau khi nhận và lập hóa đơn nốt 80 chiếc, chưa thanh toán hoặc xuất dùng: tồn là 200 chiếc trị giá 16.000.000 VND; phải trả Có 16.000.000 VND; GR/IR của chuỗi bằng không.

Nếu đơn đích cho phép nhận thêm nguyên 200 chiếc, nghĩa vụ bị trình bày vượt 120 chiếc so với phần còn lại. Nếu thực hiện hết mà không có kiểm soát khác, tồn có thể thành 320 chiếc thay vì 200 chiếc.

Nếu 120 chiếc đã nhận chưa có hóa đơn, trạng thái kinh tế đổi thành tồn 9.600.000 VND và GR/IR Có 9.600.000 VND, chưa có công nợ hóa đơn trong phạm vi này. Cần đánh giá phương án cho hóa đơn của lượng đã nhận và giới hạn đối tượng di chuyển, không dùng lại máy móc phương án số dư của nhánh đã khớp.

## 14. Dấu hiệu đã nhận diện đủ thay đổi

Bạn có thể giải thích một đối tượng nguồn trở thành gì ở đích, thuộc tính nào thay đổi ý nghĩa hoặc phạm vi và quy trình nào sẽ sử dụng nó. Bạn cũng chỉ ra được cách giữ số dư, truy vết lịch sử và tiếp tục giao dịch mà không ghi nhận thiếu hoặc hai lần.

Một thay đổi mô hình dữ liệu chỉ được xử lý đầy đủ khi ánh xạ và quy trình cùng khớp. Dữ liệu nạp thành công, số dư đối chiếu được và bước nghiệp vụ tiếp theo tạo đúng lượng, giá trị cùng chứng từ là các bằng chứng bổ sung cho nhau để functional xác nhận phương án chuyển nền tảng.