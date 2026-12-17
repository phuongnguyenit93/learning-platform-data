# Lần theo chứng từ quyết toán cước đến đơn mua dịch vụ và biên bản nghiệm thu trong MM khi áp dụng

## 1. Mục tiêu: theo được tiền, không chỉ theo được số chứng từ

Một chuyến vận tải đã kết thúc không có nghĩa là nhà vận tải đã có khoản phải trả được ghi sổ. Ngược lại, một số PO xuất hiện trong luồng chứng từ cũng chưa chứng minh dịch vụ đã được nghiệm thu hoặc chi phí đã vào đúng tài khoản. Người làm SAP Functional cần nối được ba lớp bằng chứng: dịch vụ đã thực hiện, giá trị được chấp nhận và kết quả ghi sổ.

Sau bài này, người học có thể:

- Phân biệt freight order, freight settlement document, PO dịch vụ, service entry sheet và hóa đơn nhà vận tải.
- Đi từ khoản cước của chuyến tới các chứng từ MM liên quan, rồi đi ngược từ hóa đơn về chuyến gốc.
- Chỉ ra trường nào phải đối chiếu theo dòng, thay vì kết luận đúng vì tổng tiền bằng nhau.
- Nhận biết trường hợp tích hợp tự tạo chứng từ MM và trường hợp cần xác nhận lại phạm vi triển khai.
- Xử lý tình huống mất phản hồi mà không tạo PO, SES hoặc chi phí lần thứ hai.
- Nghiệm thu ca TM-08 với cước được chấp nhận 1.100.000 đồng, giữ riêng 50.000 đồng bị yêu cầu trùng.

Đây là bài thiết kế đối chiếu trong môi trường học tập. Các bước dưới đây chưa được chạy trên một hệ thống SAP cụ thể. Mã PO dịch vụ, SES, FSD và số chứng từ kế toán do hệ thống thử trả về phải được người học ghi lại; bài không giả định những số đó đã tồn tại.

## 2. Chọn đúng nhánh triển khai trước khi lần chứng từ

### 2.1. Luồng được dùng làm điểm xuất phát

Trong nhánh freight settlement tích hợp với MM, FSD nhận dữ liệu cước từ TM để chuyển sang quy trình mua dịch vụ. Việc ghi nhận FSD có thể tạo PO dịch vụ và SES làm cơ sở cho kiểm tra hóa đơn. FSD không phải hóa đơn của nhà vận tải và không phải lệnh chuyển tiền. Một FSD có thể quyết toán một chứng từ vận tải hoặc tập hợp nhiều chứng từ theo quy trình được hỗ trợ. Xem [SAP Learning: Creating Freight Settlement Documents](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/creating-freight-settlement-documents).

Sơ đồ khái niệm:

~~~text
Nhu cầu / delivery ──> FO hoặc booking ──> Cước được chấp nhận
                                               │
                                               v
                                              FSD
                                               │
                                  tích hợp MM phù hợp
                                               v
                                   PO dịch vụ ──> SES
                                                    │
                               kiểm tra hóa đơn nhà vận tải
                                                    v
                                      Chứng từ hóa đơn / FI
                                                    │
                                      Thanh toán riêng sau đó
~~~

Mũi tên thể hiện quan hệ phải kiểm tra, không hứa rằng mọi hệ thống đều có cùng màn hình hoặc tạo chứng từ ngay lập tức. Với ca TM-08 chỉ có hai freight order đường bộ; không tự tạo thêm freight booking để làm đủ sơ đồ.

### 2.2. Bảng xác nhận phạm vi của buổi thử

Trước khi thao tác trong bản sao được cấp quyền, hoàn thành bảng sau. Nếu chưa có đáp án, đánh dấu “chưa xác nhận”, không bù bằng suy đoán.

| Điều cần xác nhận | Bằng chứng cần lưu | Ảnh hưởng tới bài thử |
|---|---|---|
| Sản phẩm, phiên bản và mô hình TM | Thông tin hệ thống hoặc tài liệu cấu hình được duyệt | Chọn tài liệu và cách xem trạng thái tương ứng |
| TM nội bộ hay hệ thống TM riêng | Sơ đồ tích hợp của môi trường thử | Xác định nơi xem phản hồi và lỗi chuyển chứng từ |
| Nhánh dịch vụ được hỗ trợ | Mô tả giải pháp của dự án | Không trộn thao tác dịch vụ truyền thống với lean services |
| Cách tạo hoặc xác định PO dịch vụ | Quy tắc đã cấu hình | Biết PO do tích hợp tạo hay tham chiếu PO có sẵn |
| Nghiệm thu dịch vụ có bước phê duyệt nào | Luồng phê duyệt thử | Phân biệt SES được tạo và dịch vụ đã được chấp nhận |
| Xử lý hóa đơn thông thường hay ERS | Thiết lập và phạm vi của kịch bản | Không đồng thời ghi hai nghĩa vụ cho cùng dịch vụ |
| Cấp độ tập hợp FSD | Quy tắc gom và các điều kiện tổ chức | Không áp đặt quan hệ một FO bằng một FSD |

Trong tài liệu học của SAP, các phần cước trên FSD có thể liên quan tới dòng PO; số SES còn phụ thuộc cấu trúc dòng. Vì vậy không dùng quy tắc “hai chuyến thì đúng hai PO và hai SES” làm tiêu chuẩn phổ quát. Tài liệu cũng phân biệt bắt đầu chuyển chứng từ với kết quả hoàn tất. Xem [SAP Learning: Mapping Freight Settlement to Materials Management](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/mapping-freight-settlement-to-materials-management).

Ví dụ riêng của SAP S/4HANA Cloud Public Edition dùng quy trình xác nhận cước để ghi nhận dồn tích và theo dõi lỗi; không nên bê nguyên tên thao tác của nhánh đó sang mọi landscape. Xem [SAP Learning: Explaining the Freight Settlement Process](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/explaining-the-freight-settlement-process_d61530e5-33a2-44f8-9d9b-7a5145882719).

Những câu hỏi trong bảng là yêu cầu khảo sát của bài học, không phải chỉ thị tự thay cấu hình. Nếu môi trường chỉ cho đọc, người học thu bằng chứng đọc và ghi rõ phần chưa thử.

## 3. Hiểu từng mắt xích trước khi đối chiếu

| Đối tượng | Câu hỏi nghiệp vụ nó giúp trả lời | Không được suy ra chỉ từ việc nó tồn tại |
|---|---|---|
| Freight order, viết tắt FO | Đơn vị vận tải nào được giao, thực hiện cho chuyến nào? | Dịch vụ đã được kế toán chấp nhận toàn bộ |
| Dòng cước trên FO/FSD | Đang tính thành phần giá nào, theo cơ sở nào? | Khoản đó đã vào sổ hoặc đã được trả |
| Freight settlement document, viết tắt FSD | Khoản dịch vụ nào đang được đưa sang quyết toán? | MM đã tạo thành công mọi chứng từ cần thiết |
| PO dịch vụ trong MM | Dịch vụ mua từ đối tác nào, dòng nào, giá trị và đối tượng nhận nào? | Đây là PO mua hàng hóa của khách hoặc nhà cung cấp hàng |
| Service entry sheet, viết tắt SES | Dịch vụ nào được ghi nhận theo PO, số lượng/giá trị ra sao? | Mọi SES đều đã được phê duyệt hoặc đã có hóa đơn |
| Hóa đơn MM | Giá trị nhà cung cấp yêu cầu đã được kiểm tra và ghi nhận thế nào? | Khoản phải trả đã được thanh toán |
| Chứng từ kế toán | Tác động ghi sổ nằm ở đâu và thuộc kỳ nào? | Bằng chứng vận tải nguồn tự nhiên đã đầy đủ |
| Thanh toán | Nghĩa vụ nào đã được chi và đối chiếu? | Đây là bước tự xảy ra khi tạo FSD |

Trong bài, “biên bản nghiệm thu trong MM” được hiểu ở cấp đối chiếu với SES và trạng thái chấp nhận dịch vụ của quy trình áp dụng. Nếu dự án có biên bản nghiệp vụ đính kèm riêng, phải ghi tham chiếu của biên bản đó; không gọi mọi tệp vận tải là SES và không coi SES tự động thay thế mọi tài liệu ký nhận bên ngoài.

Có bốn khóa dễ bị bỏ sót khi tổng tiền đã khớp:

1. **Khóa đối tác:** carrier, invoicing party và payee có thể là những vai trò cần kiểm tra riêng. Việc chúng khác nhau phải có cơ sở được duyệt.
2. **Khóa tổ chức:** đúng công ty, tổ chức mua, nhà máy hoặc phạm vi xác định dịch vụ của môi trường.
3. **Khóa nguồn:** quan hệ tới FO, chặng hoặc thành phần giá, không chỉ văn bản mô tả.
4. **Khóa ghi sổ:** tiền tệ, ngày, kỳ, tài khoản và đối tượng nhận chi phí.

Số chứng từ là điểm bắt đầu tìm kiếm; các khóa trên mới giải thích vì sao chứng từ đó thuộc cùng giao dịch.

## 4. Dữ liệu thực hành TM-08 dùng trong bài

### 4.1. Dữ kiện liên quan

Công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Hàng HH-08 tính theo chiếc, mỗi chiếc nặng 1 kg. Xe chở tối đa 50 kg.

- SO-08 bán chịu 75 chiếc cho KH-08.
- DL-81 giao 50 chiếc từ A01 ngày 10/06, được chở trên FO-81.
- DL-82 giao 25 chiếc từ A02 ngày 11/06, được chở trên FO-82 sau khi khách duyệt dời lịch nhận một ngày.
- Cước từng chuyến: 200.000 đồng cộng 8.000 đồng/kg thực giao, cộng phụ phí 50.000 đồng đúng một lần mỗi chuyến.
- VC-02 đòi tổng 1.150.000 đồng do lặp một phụ phí. Chỉ chấp nhận 1.100.000 đồng sau điều chỉnh. Khoản này vào chi phí bán hàng, chưa chi.
- DL-82 đến ERP ngày 12/06, trước khi nhận RT-08. Ngày xuất thực vẫn là 11/06; phải khớp theo khóa DL-82 với FO-82, không tạo thêm chuyến.
- AR-08 là hóa đơn bán hàng 12.000.000 đồng cho khách. RT-08 trả lại 5 chiếc và CM-08 giảm phải thu 800.000 đồng. Việc gửi lại RT-08 không tạo phiếu giảm thứ hai.

Những mốc thời gian cần giữ đúng:

| Chuyến | Xuất kho thực | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 11/06 11:20 | 12/06 07:30 |

Không lấy 23 giờ trễ cập nhật ERP của DL-82 làm thời gian vận tải; cũng không lấy ngày nhận dữ liệu làm lý do nhân đôi nghĩa vụ dịch vụ.

### 4.2. Ba khoản tuyệt đối không ghép chung

| Khoản | Đối tác / chứng từ gốc | Vai trò trong ca |
|---|---|---|
| Mua 100 chiếc HH-08 | NCC-08 / PO-08 | Mua hàng hóa, không phải PO dịch vụ vận tải sinh từ FSD |
| Cước mua 1.000.000 đồng | VC-01 / IN-08 | Phân bổ cho 100 chiếc theo quy ước ca chính |
| Cước giao khách 1.100.000 đồng | VC-02 / FO-81, FO-82 | Chi phí bán hàng, chưa thanh toán |

Trong bài này, thấy chữ “PO” chưa đủ để chọn PO-08 làm đích của FSD. Cùng một công ty có thể vừa mua hàng hóa vừa mua vận tải, nhưng đối tác, đối tượng mua và quy tắc hạch toán khác nhau.

Không chuyển cước VC-02 sang giá nhập HH-08 chỉ vì luồng có bước MM. MM là phân hệ tham gia; phân hệ đó không tự quyết định mọi khoản là hàng tồn kho.

## 5. Lập bảng cầu nối ở cấp dòng

Trước khi bấm xử lý trong môi trường thử, chuẩn bị bảng đối chiếu. Đây là biểu mẫu học tập do bài thiết kế, không phải tên bảng cơ sở dữ liệu SAP.

| Cột | Cách sử dụng |
|---|---|
| Delivery nguồn | DL-81 hoặc DL-82 |
| FO và phần nguồn | FO tương ứng; thêm chặng/dòng nếu hệ thống có |
| Carrier | VC-02 theo ca, kiểm tra định danh thực trong bản sao |
| Loại khoản cước | Cố định, theo kg, phụ phí |
| Cơ sở tính | Một chuyến hoặc khối lượng thực giao |
| Giá trị đã chấp nhận | Không lấy số nhà vận tải yêu cầu sai làm số nghiệm thu |
| FSD / dòng FSD | Ghi số hệ thống trả về, không tự đặt thành chứng từ thực |
| PO / item MM | Ghi đúng liên kết từ FSD |
| SES / item / trạng thái | Lưu cả số và trạng thái chấp nhận |
| Hóa đơn / dòng | Ghi sau khi có kết quả kiểm tra hóa đơn |
| Tham chiếu kế toán | Tài liệu chứng minh giá trị vào sổ |
| Tiền tệ, ngày và kỳ | Kiểm tra theo từng bước, không chỉ ở đầu chuỗi |
| Tình trạng ngoại lệ | Thiếu dữ liệu, chờ xử lý, bị từ chối, đã đảo hoặc hoàn tất |

Có thể một item MM trình bày gộp nhiều thành phần cước. Khi đó bảng học tập cần quan hệ cầu nối giải thích được các thành phần nguồn; không sửa dữ liệu chỉ để ép giao diện hiện ba dòng. Ngược lại, nếu nhiều item cùng mang nội dung gần giống nhau, không gộp chúng trên bảng đối chiếu trước khi xem khóa nguồn.

### Cách dùng bảng khi hai bên cùng tổng nhưng sai

Giả sử bảng đọc về có tổng 1.100.000 đồng, nhưng toàn bộ gắn FO-81. Kiểm tra tổng cộng sẽ đạt, còn truy xuất theo chuyến sẽ sai vì FO-82 không có phần dịch vụ tương ứng. Chỉ chấp nhận kết quả sau khi giải thích được giá trị được chuyển theo từng nguồn và cách hệ thống thể hiện chúng.

Tương tự, tổng đúng nhưng đối tác là VC-01 thay VC-02 vẫn là lỗi. Nó có thể tạo khoản phải trả cho sai người và làm nhầm chi phí mua hàng với chi phí giao khách.

## 6. Quy trình lần chứng từ từ TM sang MM

### Bước 1 — Chốt phạm vi dịch vụ được nghiệm thu

Mở FO-81 và FO-82 trong bản sao. Lưu delivery nguồn, đối tác, khối lượng thực, mốc thực hiện và bằng chứng phục vụ việc chấp nhận dịch vụ. Đối chiếu DL-82 cập nhật muộn với sự kiện ngày 11/06, không sinh FO mới cho sự kiện ngày 12/06.

Tách “đã thực hiện vận tải” và “đã đủ điều kiện chuyển quyết toán” thành hai cột. Chuyến đã giao xong nhưng còn thiếu dữ liệu bắt buộc vẫn phải xử lý ngoại lệ, không mặc nhiên đủ điều kiện chỉ vì trạng thái thực hiện nhìn có vẻ hoàn tất.

### Bước 2 — Đối chiếu số được chấp nhận trước FSD

Lưu bản yêu cầu 1.150.000 đồng của VC-02 và bằng chứng điều chỉnh còn 1.100.000 đồng. Phần chênh 50.000 đồng phải có lý do rõ: một phụ phí bị tính lại, không phải thuế, phí mới hay thay đổi tỷ giá.

Không dùng thêm một dòng âm không có căn cứ để che tổng sai. Nếu môi trường cần xử lý điều chỉnh theo chức năng riêng, ghi đúng cơ chế của môi trường và giữ lịch sử. Trong ca cơ sở, tiến hành kiểm tra hóa đơn theo số đã được chấp nhận, không mặc định một hóa đơn sai đã được ghi sổ.

### Bước 3 — Xác định FSD thật và phạm vi của nó

Từ document flow hoặc chức năng tra cứu tương ứng, ghi:

- Số FSD và kiểu chứng từ.
- FO nào, dòng nào hoặc chặng nào nằm trong phạm vi.
- Đối tác và các vai trò thanh toán liên quan.
- Tổng và tiền tệ.
- Trạng thái tạo, chuyển, phản hồi và lỗi nếu có.
- Dấu vết thay đổi khi khoản cước đã được điều chỉnh.

Bài không ấn định phải tạo một FSD gộp hay hai FSD riêng. Nếu bản sao chọn gộp, phải truy được cả FO-81 lẫn FO-82 và tổng 1.100.000 đồng. Nếu chọn riêng, tổng phần tương ứng của hai luồng vẫn phải bằng số đó. Không cho cùng một khoản nguồn vừa nằm trong FSD riêng vừa nằm trong FSD gộp đang có hiệu lực.

### Bước 4 — Đi từ FSD tới PO dịch vụ

Dùng liên kết chứng từ đã có thay vì tìm PO bằng số tiền rồi chọn kết quả đầu tiên. Lưu số PO, item, nhà cung cấp, mô tả dịch vụ và định khoản được áp dụng. Xem PO history hoặc phần luồng chứng từ tương đương theo đúng phiên bản.

Trong nhánh được tài liệu SAP mô tả, PO/SES tạo từ quá trình ghi nhận FSD phục vụ xử lý dồn tích chi phí và kiểm tra hóa đơn. Việc ánh xạ đơn vị tổ chức mua TM sang dữ liệu MM là một phần cấu hình tích hợp cần có. Xem [SAP Learning: Mapping Freight Settlement to Materials Management](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/mapping-freight-settlement-to-materials-management).

Nếu không có PO đích, chưa kết luận rằng MM đã thất bại hoàn toàn. Ghi trạng thái và log trước, kiểm tra phạm vi giải pháp và liệu xử lý vẫn đang chờ. Chỉ xử lý lại sau khi biết chứng từ nào đã tồn tại.

### Bước 5 — Đi từ item PO tới SES và bằng chứng chấp nhận

Đối chiếu đúng item, dịch vụ, khối lượng hoặc cơ sở thanh toán và giá trị. Nếu hệ thống dùng đơn vị dịch vụ khác kg, lưu cách giải thích; 25 kg trên vận tải không buộc phải hiện thành quantity 25 trên mọi item dịch vụ.

Ghi tách:

1. SES chưa tồn tại.
2. SES đã tồn tại nhưng dịch vụ chưa ở trạng thái chấp nhận cần thiết.
3. SES đã được chấp nhận, còn bước hóa đơn.
4. SES đã bị hủy hoặc đảo trong một nhánh điều chỉnh.

Một bản chụp chỉ thấy số SES không đủ cho nghiệm thu. Nó phải có trạng thái, giá trị và liên kết item để người khác kiểm tra lại. Nếu có biên bản bên ngoài, tham chiếu biên bản phải khớp chuyến và đối tác; không dùng biên bản của lần giao khác.

### Bước 6 — Lần tới hóa đơn và dấu vết kế toán

Nhánh nhận hóa đơn thông thường dùng dữ liệu mua dịch vụ để kiểm tra số nhà vận tải yêu cầu. SAP cũng hỗ trợ ERS trong điều kiện được cấu hình; đó là nhánh khác, không phải một hóa đơn cần ghi thêm sau hóa đơn thông thường. Tài liệu mô tả việc cập nhật FSD theo kết quả kiểm tra hóa đơn và phân biệt bước đó với thanh toán. Xem [SAP Learning: Verifying Carrier Invoices and Self-Billing](https://learning.sap.com/courses/charges-and-settlement-in-sap-s-4hana-transportation-management/verifying-carrier-invoices-and-self-billing).

Trong bài thử, kiểm tra hóa đơn VC-02 về đúng phạm vi FO-81/82 và tổng được chấp nhận. Ghi chứng từ kế toán, số dư nghĩa vụ và tình trạng thanh toán. “Chưa chi” là một kết quả cần bảo vệ, không phải lỗi phải chữa bằng chạy thanh toán.

### Bước 7 — Đối chiếu ngược và khóa hồ sơ bằng chứng

Chọn hóa đơn hoặc SES đích, đi ngược về PO, FSD và FO. Một người kiểm tra khác phải tìm lại được DL-81/DL-82 mà không cần biết trước số tiền.

Đối chiếu xuôi phát hiện thiếu chứng từ đích. Đối chiếu ngược giúp phát hiện chứng từ không có căn cứ, sai tham chiếu và bản trùng. Hai hướng bổ sung cho nhau; chỉ mở được một link một chiều chưa chứng minh toàn chuỗi đúng.

## 7. Hiểu tác động kế toán mà không cộng chi phí hai lần

Để luyện đối chiếu, dùng mô hình cầu nối giản lược sau cho nhánh dịch vụ đã chấp nhận. Đây không phải chỉ dẫn chọn tài khoản SAP mặc định; tài khoản và cách ghi thực phải lấy từ bản sao cùng cấu hình được duyệt.

~~~text
Khi dịch vụ được chấp nhận và chi phí được ghi nhận:
  Chi phí giao khách                  1.100.000
      Đối ứng cầu nối dịch vụ         1.100.000

Khi hóa đơn khớp được ghi nhận:
  Đối ứng cầu nối dịch vụ              1.100.000
      Phải trả VC-02                  1.100.000

Sau hai bước:
  Chi phí ròng                        1.100.000
  Đối ứng cầu nối còn lại                      0
  Phải trả VC-02 chưa chi              1.100.000
~~~

Mô hình minh họa nguyên tắc đối chiếu số dư; không giả định tên tài khoản, mã tài khoản, ngày hạch toán hay thời điểm ghi nhận cụ thể chưa được bộ đề cấp. Nếu môi trường có cách thể hiện khác, người học giải thích bằng chứng từ thực thay vì ép bút toán theo hình.

Các lỗi cần phát hiện:

- Ghi chi phí khi chấp nhận dịch vụ rồi lại ghi đủ chi phí một lần nữa khi nhập hóa đơn khớp.
- Lấy FSD 1.100.000 cộng hóa đơn 1.100.000 để báo “chi phí vận tải 2.200.000”.
- Kết luận chưa có chi phí chỉ vì chưa thanh toán.
- Cộng 1.100.000 cước giao khách vào 1.000.000 cước mua để định giá hàng tồn.
- Cộng thêm 50.000 phụ phí bị từ chối vào số dư chờ thanh toán mà không có nghĩa vụ hợp lệ.

Theo ca chính, cước bán 1.100.000 đồng là một khoản chi phí duy nhất; VC-02 vẫn còn phải trả 1.100.000 đồng tại cuối kỳ. PAY-08 gồm trả NCC-08 và VC-01, không có VC-02. Không đưa VC-02 vào lô mô phỏng đó để làm số phải trả về 0.

Việc có chênh số dư cầu nối tại một thời điểm trung gian không tự chứng minh lỗi. Trước hết phải xác định kỳ, trạng thái SES/hóa đơn và khoản nào đã xử lý. Tuy nhiên, ở điểm chốt nghiệm thu đã định là mọi bước hóa đơn khớp hoàn tất, phần cầu nối chưa giải thích được phải được đưa vào danh sách ngoại lệ.

## 8. Ngoại lệ: xử lý dựa trên bằng chứng, không làm lại từ đầu

### 8.1. FSD đã chuyển nhưng chưa thấy phản hồi

Không lập FSD khác ngay. Ghi số FSD, thời điểm yêu cầu và nội dung phản hồi gần nhất; đọc lại document flow và kết quả MM. Có thể xử lý vẫn đang chạy hoặc chứng từ đích đã có nhưng phản hồi chưa được cập nhật.

Bài thử chỉ đạt khi kết quả sau xử lý lại vẫn có một nghĩa vụ cho mỗi phần dịch vụ. Kiểm tra theo khóa nguồn và quan hệ chứng từ, không chỉ bằng cách đếm tổng số PO trong một màn hình.

### 8.2. PO tồn tại nhưng thiếu SES

Đánh dấu luồng chưa hoàn tất. Kiểm tra item PO đúng chưa, lỗi ở đâu, và trạng thái nào cho phép xử lý tiếp theo cơ chế của môi trường. Không tự tạo một PO dịch vụ thứ hai chỉ vì tìm không thấy SES.

Nếu giải pháp cho phép tạo hoặc xử lý lại SES từ luồng hiện hữu, người học thực hiện theo quyền của bản sao và lưu kết quả. Nếu chỉ có quyền đọc, mô tả bước đề nghị và giữ trạng thái ngoại lệ.

### 8.3. SES có số nhưng chưa được chấp nhận

Dừng kết luận “đã nghiệm thu”. Kiểm tra ai có quyền chấp nhận, dữ liệu dịch vụ và bằng chứng thực hiện còn thiếu gì. Không sửa giá trị để vượt quy trình phê duyệt hoặc mượn quyền của người khác.

Mục đích của bài không phải làm mọi trạng thái xanh; mục đích là giải thích đúng trạng thái thật, trách nhiệm và giá trị đang chờ.

### 8.4. Hóa đơn 1.150.000 so với dịch vụ 1.100.000

Ca chính đã quy định nguyên nhân là lặp một phụ phí. Giữ bản yêu cầu sai, chỉ ra 50.000 đồng không được chấp nhận và lấy bằng chứng điều chỉnh. Không tự coi phần chênh là “unplanned cost” hợp lệ.

Nếu tạo nhánh thử một hóa đơn sai đã được ghi sổ, phải tách khỏi ca chính và khôi phục dữ liệu trước khi thử. Mọi điều chỉnh sau ghi sổ phải theo cơ chế hóa đơn/đảo/ghi giảm được phép của bản sao, có lịch sử và quyền duyệt; không sửa trực tiếp chứng từ đã ghi sổ.

### 8.5. Phiếu DL-82 đến muộn

Khóa DL-82 và FO-82 nhận diện cùng dịch vụ ngày 11/06. Mốc ERP 12/06 là mốc ghi nhận thông tin, không tạo thêm 25 kg dịch vụ mới. Lưu đồng thời giờ sự kiện và giờ hệ thống nhận.

Kiểm tra cước sau cập nhật muộn không nhảy từ hai chuyến thành ba chuyến, không thêm một lần phí cố định và không thêm phụ phí chuyến thứ ba.

### 8.6. Khách trả 5 chiếc sau giao

RT-08 và CM-08 thuộc luồng hàng trả và giảm phải thu khách. Bộ đề không cấp một chuyến vận tải hoàn riêng hoặc một thỏa thuận giảm cước VC-02 vì hàng trả. Vì vậy không tự giảm FO-82 từ 25 kg xuống 20 kg hay hạ cước đã thực hiện xuống mức mới.

Nếu muốn học vận tải hoàn, cần tạo ca độc lập với dữ liệu được duyệt; không bổ sung tùy ý vào ca này.

## 9. Bài thực hành: tự lập hồ sơ trước khi xem phần đối chiếu

### 9.1. Yêu cầu và dữ liệu được phép dùng

Dùng đúng ca TM-08 ở mục 4. Chọn một môi trường thử có nhánh TM–MM đã được xác nhận, hoặc làm hồ sơ thiết kế chỉ đọc nếu chưa có hệ thống. Không dùng tài khoản ngân hàng thật và không thực hiện thanh toán.

Bài giao không cấp số FSD, PO dịch vụ, SES hoặc hóa đơn VC-02. Hãy để trống các số thực chưa có bằng chứng. Có thể dùng nhãn “FSD của FO-81” trong bản thiết kế, nhưng phải ghi rõ đó là nhãn đối chiếu, không phải số chứng từ đã được tạo.

### 9.2. Nhiệm vụ

1. Hoàn thành bảng xác nhận phạm vi triển khai. Chỉ rõ nhánh nhận hóa đơn hay ERS được dùng.
2. Tính cước theo từng chuyến và thành phần, rồi giải thích khoản chênh giữa yêu cầu VC-02 và số được chấp nhận.
3. Lập bảng cầu nối FO–FSD–PO–SES–hóa đơn, phân biệt số thực và nhãn thiết kế.
4. Thực hiện hoặc mô tả cách truy chứng từ theo hai hướng. Chỉ rõ điều kiện “PO có rồi, SES chưa hoàn tất”.
5. Lập bảng trạng thái riêng cho vận tải, FSD, SES, hóa đơn và thanh toán. Không dùng một cột “done” cho toàn bộ.
6. Đối chiếu chi phí ròng và số phải trả VC-02 theo mô hình kế toán đã xác nhận. Kiểm tra không ghi chi phí hai lần.
7. Thiết kế phép thử nhận lại phản hồi của cùng lần chuyển FSD. Chỉ rõ bằng chứng đủ để phát hiện trùng, không chỉ kết luận “không lỗi”.
8. Giải thích vì sao PO-08, IN-08 và PAY-08 không phải ba đích có thể tùy chọn cho khoản VC-02.

### 9.3. Hồ sơ đầu ra

Nộp bảng số học, ma trận truy xuất và danh sách ngoại lệ. Mỗi dòng kết quả cần có cột “đã chạy”, “chỉ đọc” hoặc “thiết kế”; không ghi “đạt trên SAP” nếu chỉ tính tay.

Đối với bản chạy thử, giữ ảnh hoặc bản trích xuất chứa đủ khóa chứng từ, dòng, trạng thái, tiền tệ và giá trị. Lược bỏ dữ liệu riêng tư không cần thiết. Với bản thiết kế, giữ các ô số chứng từ chưa biết ở trạng thái chưa xác nhận thay vì điền số giống thật.

## 10. Tự đối chiếu sau khi hoàn thành

### 10.1. Số học đúng của hai chuyến

| Thành phần | FO-81, 50 kg | FO-82, 25 kg | Tổng |
|---|---:|---:|---:|
| Phí cố định | 200.000 | 200.000 | 400.000 |
| Theo khối lượng | 400.000 | 200.000 | 600.000 |
| Phụ phí một lần/chuyến | 50.000 | 50.000 | 100.000 |
| **Cước được chấp nhận** | **650.000** | **450.000** | **1.100.000** |

Phép kiểm tra:

~~~text
FO-81 = 200.000 + 50 × 8.000 + 50.000 = 650.000
FO-82 = 200.000 + 25 × 8.000 + 50.000 = 450.000
Tổng chấp nhận = 1.100.000
Yêu cầu sai = 1.150.000
Phần từ chối = 50.000
~~~

Bộ đề chỉ cho biết lặp một phụ phí, không chỉ định nó thuộc chuyến nào. Nếu bản yêu cầu không có chi tiết, không tự ghi phụ phí trùng thuộc FO-81 hoặc FO-82. Ghi “chưa xác định dòng trên yêu cầu VC-02” và lấy chi tiết cần thiết trước khi kết luận cấp dòng.

### 10.2. Quan hệ và ranh giới phải giải thích được

| Câu kiểm tra | Kết quả mong đợi |
|---|---|
| FO-81 nối delivery nào? | DL-81, 50 chiếc/50 kg |
| FO-82 nối delivery nào? | DL-82, 25 chiếc/25 kg, ngày thực 11/06 |
| Số FSD bắt buộc là một hay hai? | Không kết luận khi chưa biết quy tắc; phải truy đủ phạm vi và không chồng phần nguồn |
| PO-08 có phải PO dịch vụ VC-02 không? | Không, PO-08 mua HH-08 từ NCC-08 |
| SES có số có đủ kết luận nghiệm thu không? | Không, cần trạng thái và đúng item/giá trị |
| RT-08 có làm giảm cước FO-82 xuống 20 kg không? | Không theo dữ liệu ca đã cấp |
| Hóa đơn AR-08 có phải hóa đơn cước VC-02 không? | Không, đó là hóa đơn bán cho KH-08 |
| Cước VC-02 vào giá nhập hay chi phí bán? | Chi phí bán hàng theo quy ước ca |
| Số phải trả VC-02 cuối ca? | 1.100.000 đồng, chưa chi |
| PAY-08 có chi cho VC-02 không? | Không |
| Tổng chi phí nếu SES và hóa đơn cùng thể hiện 1.100.000? | Chi phí ròng một lần 1.100.000, không cộng hai giá trị chứng từ |

Không có “đáp án số chứng từ SAP” chung cho mọi người học. Số thực phụ thuộc môi trường; tiêu chuẩn đúng nằm ở quan hệ, trạng thái, giá trị và bằng chứng của cùng một phạm vi.

### 10.3. Ma trận kiểm tra tối thiểu

Mỗi phép thử âm dưới đây phải đặt lại dữ liệu hoặc dùng bản sao độc lập trước khi thử tiếp. Chúng không bổ sung giao dịch vào ca chính.

| Phép thử | Lỗi cố tình đưa vào | Dấu hiệu cần phát hiện | Điều kiện qua |
|---|---|---|---|
| Cơ sở | Hai FO đúng, cước đúng | Mọi khóa nối được | Tổng 1.100.000, truy được đủ hai chuyến |
| Phụ phí trùng | Yêu cầu tăng 50.000 | Chênh với số được duyệt | Không tạo thêm nghĩa vụ được chấp nhận |
| Sai đối tác | Gán VC-01 thay VC-02 | Tổng đúng nhưng người hưởng sai | Từ chối nghiệm thu hoặc giữ ngoại lệ |
| Sai loại PO | Chọn PO-08 hàng hóa | Đối tượng mua không phải dịch vụ vận tải | Không chấp nhận chỉ vì có số PO |
| Mất phản hồi | Chuyển yêu cầu rồi không thấy kết quả | Trạng thái chưa chắc chắn | Tra chứng từ đích trước khi xử lý lại |
| Thiếu SES | Có PO nhưng phần nghiệm thu chưa xong | Chuỗi dừng giữa MM | Không kết luận đã chấp nhận dịch vụ |
| Trùng phản hồi | Nhận lại thông tin cùng giao dịch | Nguy cơ nhân đôi đích/chi phí | Một nghĩa vụ cho mỗi phần nguồn |
| DL-82 đến muộn | Cập nhật 12/06 | Nguy cơ coi là chuyến mới | Vẫn đúng FO-82, không tăng cước |
| RT-08 gửi lại | Yêu cầu trả hàng lặp | Nguy cơ tác động sai luồng cước | Không tự tạo khoản vận tải hoàn |
| Hóa đơn khớp | Đưa hóa đơn 1.100.000 sau dịch vụ đã ghi | Nguy cơ ghi thêm chi phí | Chi phí ròng không nhân đôi |
| Chỉ thiết kế | Không có hệ thống chạy | Dễ ghi quá mức bằng chứng | Báo đúng “thiết kế”, không báo đã chạy |

## 11. Tiêu chí nghiệm thu và cách bàn giao ngoại lệ

Chỉ kết luận bài thử luồng TM–MM đạt khi đáp ứng đồng thời:

- Đã xác định nhánh triển khai và cách xử lý hóa đơn; những bước không áp dụng được ghi rõ.
- Hai FO được truy về đúng delivery, đối tác và dịch vụ thực hiện.
- Cước được chấp nhận là 650.000 và 450.000 đồng theo nguồn; không còn 50.000 phụ phí trùng trong nghĩa vụ hợp lệ.
- Chuỗi FSD–PO–SES có bằng chứng ở cấp cần thiết, không chỉ ảnh tổng.
- Trạng thái tạo chứng từ không bị nhầm với trạng thái chấp nhận dịch vụ hoặc kiểm tra hóa đơn.
- Truy ngược từ chứng từ MM/hóa đơn về được phạm vi FO tương ứng.
- Chi phí và khoản phải trả được đối chiếu riêng, không cộng giá trị qua các tầng.
- Khoản VC-02 chưa chi vẫn còn 1.100.000 đồng và không bị đưa vào PAY-08.
- Phép thử lặp và cập nhật muộn không làm tăng số chuyến, nghĩa vụ hoặc chi phí.
- Phân biệt rõ kết quả đã chạy và kết luận chỉ dựa trên tài liệu.

Nếu chưa đạt, bàn giao ngoại lệ theo mẫu: **nguồn nào → dừng ở bước nào → giá trị ảnh hưởng → bằng chứng đã có → người/phần việc cần xử lý → điều kiện kiểm tra lại**. Ví dụ: “FO-82 đã có FSD và PO liên kết, chưa có SES được chấp nhận; phần dịch vụ 450.000 đồng chưa đủ bằng chứng nghiệm thu; cần kiểm tra lỗi/trạng thái MM trước khi kiểm tra hóa đơn”.

Không ghi “SAP lỗi, làm lại toàn bộ” khi chưa biết phần đã thành công. Một hồ sơ ngoại lệ chính xác còn hữu ích hơn một trạng thái hoàn tất không có căn cứ.

## 12. Ghi nhớ

Freight settlement là cầu nối từ cước vận tải sang mua dịch vụ và kế toán, không phải một lần thanh toán. Hãy theo cùng một phần dịch vụ qua **nguồn → FSD → item PO → SES/trạng thái chấp nhận → hóa đơn → tác động kế toán**; sau đó đi ngược để tìm bản trùng và chứng từ thiếu căn cứ.

Trong TM-08, kết quả cần bảo vệ là hai chuyến hợp lệ, cước giao khách 1.100.000 đồng và khoản phải trả VC-02 chưa chi cùng giá trị. Con số đúng chỉ có ý nghĩa khi thuộc đúng chuyến, đúng người, đúng đối tượng chi phí và đúng trạng thái.
