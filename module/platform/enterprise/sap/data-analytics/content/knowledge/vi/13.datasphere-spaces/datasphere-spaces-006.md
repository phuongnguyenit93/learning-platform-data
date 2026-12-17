# Thống nhất tên đối tượng, ý nghĩa và chủ sở hữu

> **Trọng tâm bài học:** Nối đúng tên nhìn thấy với định danh kỹ thuật, hợp đồng số liệu và người chịu trách nhiệm của từng đối tượng Datasphere. **Nguyên tắc cốt lõi:** Phải kiểm locator, grain, công thức và phạm vi chứng từ trước khi chấp nhận hai tên là cùng nghĩa; đổi nhãn hoặc owner không tự đổi logic, quyền hay bản đang được tiêu thụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hai đối tượng trùng tên hiển thị, kể cả khi tên kỹ thuật cũng giống nhau nhưng nằm ở hai space khác nhau.
- Giải thích mỗi cột tiền đo điều gì, trên cấp chi tiết nào, thuộc đơn vị và phạm vi nào.
- Xác định ai quyết định ý nghĩa, ai duy trì mô hình, ai xử lý chất lượng dữ liệu và ai xác nhận báo cáo tiêu thụ.
- Phân loại đổi nhãn, đổi tài liệu, đổi logic và tạo đối tượng kế nhiệm; không coi chúng là một thao tác “rename”.
- Đối chiếu số liệu và bằng chứng phụ thuộc trước khi chấp nhận một thay đổi được đề xuất.
- Lập hồ sơ nghiệm thu phân biệt thiết kế trên giấy, metadata catalog và kết quả runtime, ghi rõ ngoại lệ cùng điều kiện thử lại.

Một nhà phân tích tìm thấy hai đối tượng đều có tên hiển thị “Doanh thu thuần”. Một đối tượng trả 1.100 USD, đối tượng kia trả 1.210 USD cho cùng công ty và kỳ. Cả hai đều đọc đủ chứng từ và cộng đúng cột của mình. Sai sót nằm ở việc người dùng coi hai tên giống nhau là hai cách gọi của cùng một chỉ tiêu, trong khi một bên chưa gồm thuế và bên kia đã gồm thuế.

Trong SAP Datasphere, thống nhất tên không chỉ là sửa chữ trên màn hình. Công việc cần hoàn thành là gắn **đúng định danh kỹ thuật với đúng hợp đồng dữ liệu và đúng người chịu trách nhiệm**, rồi kiểm chứng rằng người tiêu thụ đang dùng chính hợp đồng ấy. Bài này nằm trong chương Không gian Datasphere của SAP Data Analytics, nối việc tổ chức space với yêu cầu truy vết từ sản phẩm dữ liệu về chứng từ SAP.

> **Phạm vi thực hành:** Tất cả space, đối tượng, vai trò tổ chức, chứng từ và số tiền trong bài là dữ liệu tổng hợp. Những hồ sơ và quy ước đặt tên dưới đây do tình huống học tập đề xuất, không phải cấu trúc cấu hình hoặc tiêu chuẩn bắt buộc của SAP. Mã JavaScript chỉ tính trên hằng số, không kết nối SAP, không tạo hay đổi tên đối tượng thật, không thay quyền và không xuất dữ liệu thật.

## 1. Bối cảnh và các khái niệm phải tách riêng

Hồ sơ tên–nghĩa–chủ sở hữu phải dùng được cho cả người chọn dữ liệu lẫn người rà soát thay đổi. Phần tiếp theo tách từng lớp nhận diện trước khi lập hợp đồng và số đối chiếu của NAME-06.

### 1.1. Sáu thứ thường bị gọi chung là tên

| Thành phần | Câu hỏi nó trả lời | Điều nó không tự chứng minh |
|---|---|---|
| Tên nghiệp vụ của đối tượng | Người đọc nên hiểu đối tượng phục vụ việc gì? | Đúng công thức, đúng quyền hoặc đã cập nhật runtime |
| Tên kỹ thuật | Mô hình hoặc mã tham chiếu đối tượng nào trong space? | Ý nghĩa nghiệp vụ đầy đủ và duy nhất trên mọi tenant |
| Tên hoặc nhãn trong catalog | Người tìm kiếm nhìn thấy asset được mô tả thế nào? | Nguồn đã được đổi tên hoặc thay đổi logic |
| Thuật ngữ nghiệp vụ | Khái niệm được định nghĩa thống nhất là gì? | Mọi asset gắn thuật ngữ đều tính đúng |
| Tên measure/cột | Giá trị đang biểu diễn đại lượng gì? | Grain, tiền tệ, dấu và quy tắc tổng hợp đã đúng |
| Người tạo/sửa gần nhất | Ai đã thực hiện một thao tác? | Ai có quyền quyết định định nghĩa và chịu trách nhiệm vận hành |

[Tài liệu tạo SQL view của SAP](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/81920e4d583f45fd8761c662d3c8abab.html) phân biệt Business Name với Technical Name. Business Name giúp người đọc nhận biết; Technical Name được dùng khi tham chiếu bằng mã. Với loại đối tượng này, technical name không sửa được sau khi lưu. Vì vậy, một yêu cầu đổi tên phải chỉ rõ đang nói đến lớp nào, không hứa đổi định danh đã lưu chỉ bằng cách sửa nhãn.

### 1.2. Tên rõ là cửa vào, không phải bằng chứng cuối

Một tên như “Doanh thu hóa đơn trước thuế” tốt hơn “Sales Final New”. Nhưng tên đó vẫn chưa cho biết có lấy chứng từ nháp không, kỳ nào được dùng hay số tiền có giữ dấu âm. Bởi vậy, tên cần đi với một định nghĩa ngắn và liên kết tới hợp đồng đầy đủ.

Ngược lại, một tên kỹ thuật không đẹp vẫn có thể đang là giao diện ổn định của nhiều mô hình. Chỉ để làm tên đồng đều mà tạo một đối tượng thay thế có thể kéo theo chuyển tham chiếu, kiểm thử lại và phối hợp người tiêu thụ. Cần cân lợi ích nhận diện với rủi ro của thay đổi; không đổi một hợp đồng đang dùng chỉ để bảng danh mục nhìn ngay hàng.

## 2. Định danh đúng đối tượng trước khi tranh luận tên

### 2.1. Tên kỹ thuật duy nhất trong space, không phải toàn tổ chức

[SAP Learning: Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74) nêu tên kỹ thuật là duy nhất trong một space; thống nhất cách đặt tên giữa các space cần thêm quản trị của tổ chức. Tài liệu cũng khuyến nghị tránh tiền tố SAP cho nội dung tự xây dựng để không lẫn với business content do SAP cung cấp. Đây không phải lý do để coi hai đối tượng cùng technical name ở hai space là một bản duy nhất.

Trong bài, dùng một **locator hồ sơ** gồm môi trường, Space ID, technical name và loại đối tượng. Đây là cách ghi bằng chứng để người rà soát tìm đúng nơi, **không phải cú pháp truy vấn, URL hay định dạng ID chính thức của SAP**. Nếu công cụ cung cấp ID hoặc liên kết chính thức, lưu tham chiếu đó ở nơi được phép và vẫn ghi đủ ngữ cảnh để tránh nhầm môi trường.

| Trường định danh trong hồ sơ | Ví dụ tổng hợp | Vì sao cần |
|---|---|---|
| Môi trường/tenant tham chiếu | LAB_DSP_QA | Không nhầm mô hình thử với bản đang được sử dụng nơi khác |
| Space ID kỹ thuật | FIN_CORE | Phân biệt đối tượng trùng tên giữa các space |
| Technical Name | V_NET_SALES | Tra đúng đối tượng mà mô hình tham chiếu |
| Loại đối tượng | SQL view, semantic usage Fact | Phân biệt view với analytic model hoặc bản dữ liệu khác |
| Business Name quan sát | Doanh thu thuần | Giải thích cách người dùng đã tìm thấy đối tượng |
| Bản thiết kế/runtime được xét | FIN_DEP_07 trong hồ sơ giả lập | Không đánh đồng mô tả đang sửa với logic được tiêu thụ |
| Mốc dữ liệu | S1 | Cùng mô hình vẫn có số khác khi dữ liệu khác mốc |

Các mã FIN_DEP_07, COM_DEP_03 và S1 bên dưới là mã bằng chứng của bài, không phải cam kết rằng SAP dùng một chuỗi version theo định dạng ấy.

### 2.2. Hai đối tượng khởi đầu của tình huống NAME-06

Nhóm tài chính cần báo cáo hóa đơn trước thuế theo kỳ tài chính. Nhóm thương mại cần giá trị hóa đơn gồm thuế để đối chiếu một câu hỏi khác. Hai nhóm cùng đặt tên quá ngắn; nhóm thứ hai còn để một tên kỹ thuật gợi ý sai rằng đó là tiền trước thuế.

| Thuộc tính | Đối tượng A | Đối tượng B |
|---|---|---|
| Môi trường | LAB_DSP_QA | LAB_DSP_QA |
| Space ID | FIN_CORE | COMM_BI |
| Technical Name đang có | V_NET_SALES | V_NET_SALES |
| Business Name ban đầu | Doanh thu thuần | Doanh thu thuần |
| Loại trong tình huống | SQL view, Fact | SQL view, Fact |
| Cột tiền đầu ra đang có | AMOUNT | AMOUNT |
| Logic được giả định trong case | NET_TXN | NET_TXN + TAX_TXN |
| Phiên bản hợp đồng | BILL_NET_1 | BILL_GROSS_1 |
| Mã bằng chứng runtime giả lập | FIN_DEP_07 | COM_DEP_03 |
| Nhóm quyết định ý nghĩa | FIN_DOMAIN | COMM_DOMAIN |
| Người tiêu thụ đã biết | AM_BILL_CTRL, báo cáo FIN_CTRL | AM_BILL_VALUE, workbook COMM_VALUE |

Không cho phép hai đối tượng có cùng technical name trong **cùng một space** rồi dùng loại đối tượng để hợp thức hóa việc trùng. Loại đối tượng ở bảng là một thuộc tính kiểm chứng; phạm vi space vẫn phải được xác định đúng.

**Nhận định ban đầu:** chưa đủ căn cứ chọn A chỉ vì nằm trong FIN_CORE, cũng chưa đủ căn cứ chọn B vì ngày sửa mới hơn. Cần kiểm nguồn, hợp đồng và kết quả của đúng câu hỏi nghiệp vụ. Bảng này chỉ chỉ ra nơi phải tìm bằng chứng.

## 3. Đặt tên theo điều cần phân biệt, không nhồi mọi metadata vào tên

### 3.1. Tách quy tắc kỹ thuật của sản phẩm khỏi quy ước của nhóm

[SAP Help: Rules for Technical Names](https://help.sap.com/docs/SAP_DATASPHERE/0c3780ad05fd417fa27b98418535debd/982f9a30d4ab49c8b019cfaf3dc08391.html) là nơi tra ràng buộc theo loại đối tượng. Không áp một giới hạn độ dài của Space ID cho mọi table, view hoặc connection. Bài chỉ dùng tên ngắn gồm chữ, số và gạch dưới; không dựa vào một con số giới hạn chung cho tất cả loại đối tượng.

Quy ước học tập đề xuất cho đối tượng **mới**, chưa phải kế hoạch sửa hàng loạt:

| Thành phần quy ước | Ý nghĩa trong NAME-06 | Ví dụ |
|---|---|---|
| F_ | Fact phục vụ câu hỏi có số đo | F_BILL_GROSS_V1 |
| D_ | Dimension dùng phân loại, nếu có | D_COMPANY |
| AM_ | Analytic model tiêu thụ fact | AM_BILL_CTRL |
| BILL | Miền dữ kiện hóa đơn của bài | Không dùng một tên SALES cho mọi nghĩa |
| NET hoặc GROSS | Phân biệt tiền trước/sau thuế | Không suy thuế suất từ chữ GROSS |
| V1 | Thế hệ hợp đồng của đội trong bài | Không phải version repository của SAP |

Quy ước này không được dùng để đoán loại thật của một đối tượng cũ. Một view có tiền tố D_ vẫn phải được mở metadata để kiểm; tiền tố không thay Semantic Usage. Nếu tên và metadata mâu thuẫn, ghi thành vấn đề cần xử lý, không sửa logic theo điều người đọc đoán từ tiền tố.

### 3.2. Tên nghiệp vụ phải diễn đạt khác biệt có giá trị

Đề xuất nhãn:

- A: **Doanh thu hóa đơn trước thuế**.
- B và đối tượng kế nhiệm của B: **Giá trị hóa đơn gồm thuế**.

Thêm một câu mô tả ngắn cạnh mỗi tên: “Giữ dấu theo dòng hóa đơn đã ghi nhận, theo năm/kỳ tài chính, số tiền trong tiền tệ giao dịch; không quy đổi.” Không gọi số ở B là doanh thu thuần nếu định nghĩa của tổ chức không chấp nhận cách dùng đó.

Không cần đưa công ty A100 hoặc kỳ 011 vào tên vì đó là biến/phạm vi truy vấn có thể đổi, không phải bản chất cố định của đối tượng. Nếu một đối tượng **cố định** A100, điều đó phải nằm trong định nghĩa và được phản ánh đủ rõ để không bị dùng như nguồn đa công ty.

### 3.3. Không đưa người và thông tin nhạy cảm vào technical name

Tên như F_BILL_LAN_PERSONAL_2026 có ba vấn đề: gắn sở hữu với một cá nhân, khó bàn giao và có thể lộ thông tin không cần thiết qua metadata. Dùng vai trò tổ chức trong sổ trách nhiệm thay vì mã hóa tên người trong định danh.

[SAP Help: Create a Space](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/bbd41b82ad4d4d9ba91341545f0b37e7.html) lưu ý Space ID xuất hiện trong Open SQL schema và công cụ theo dõi; không nên chứa dữ liệu cá nhân hoặc kinh doanh nhạy cảm. Với bài này, FIN_CORE và COMM_BI chỉ là tên tổng hợp không chứa bí mật.

## 4. Viết hợp đồng ý nghĩa đủ để kiểm bằng chứng từ

### 4.1. Mẫu hợp đồng không phải file cấu hình để import

Bảng sau là hồ sơ nghiệp vụ do case quy định. Không chép nó vào trình soạn CSN, YAML cấu hình hay API và cho rằng đã triển khai được một mô hình Datasphere.

| Thành phần | BILL_NET_1 của A | BILL_GROSS_1 của B |
|---|---|---|
| Câu hỏi | Tổng tiền hóa đơn trước thuế đã ghi nhận trong kỳ là bao nhiêu? | Tổng giá trị hóa đơn gồm thuế đã ghi nhận trong kỳ là bao nhiêu? |
| Grain đầu vào/đầu ra chi tiết | Một dòng hóa đơn tổng hợp | Cùng grain của fixture |
| Khóa dòng | SOURCE, CLIENT, COMPANY, FISC_YEAR, DOC, ITEM | Cùng khóa |
| Khóa chứng từ | SOURCE, CLIENT, COMPANY, FISC_YEAR, DOC | Cùng khóa |
| Định nghĩa amount | NET_TXN có dấu | NET_TXN + TAX_TXN có dấu |
| Kỳ | FISC_YEAR và PERIOD đã có trên fixture | Cùng năm/kỳ để so case |
| Trạng thái | Chỉ POSTED | Chỉ POSTED |
| Tiền tệ | CURR của từng dòng | CURR của từng dòng |
| Quy đổi | Không | Không |
| Tổng hợp | SUM trong cùng CURR và đúng phạm vi | SUM trong cùng CURR và đúng phạm vi |
| Dòng âm | Giữ nguyên dấu | Giữ nguyên dấu cả net lẫn tax |
| Dòng 0 | Vẫn giữ khóa và đếm dòng | Cùng quy tắc |
| Thiếu tiền | Ngoại lệ; không thay bằng 0 | Thiếu NET_TXN hoặc TAX_TXN đều chặn kết luận gross đầy đủ |
| Phạm vi U_A | A100 | A100 |
| Phạm vi U_AB | A100 và B200 | A100 và B200 |
| Mốc dữ liệu | S1 | S1 |

Đây là hợp đồng **tương ứng với fixture**, không khẳng định mọi hệ thống SAP có khóa như trên hoặc một hóa đơn luôn có thuế suất 10%. Kỳ tài chính được lấy từ trường PERIOD đã xác nhận, không tính bằng tháng dương lịch. Nếu áp dụng vào nguồn thật, cần xác nhận đối tượng nguồn được hỗ trợ, grain và ý nghĩa trường với chủ dữ liệu trước khi dùng cùng cách kiểm.

### 4.2. Từ điển cột bảo vệ khỏi tên AMOUNT quá rộng

| Cột fixture | Định nghĩa và điều phải kiểm | Nguy cơ nhầm |
|---|---|---|
| LINE_ID | Mã ngắn duy nhất để người học đối chiếu bảng | Không thay khóa nghiệp vụ đầy đủ ở triển khai |
| DOC, ITEM | Mã hóa đơn và dòng, giữ dạng text | Cắt số 0 đầu hoặc đếm DOC không kèm phạm vi |
| FISC_YEAR, PERIOD | Năm và kỳ tài chính trong case | Trộn năm hoặc coi PERIOD là tháng luôn đúng |
| NET_TXN | Số tiền dòng trước thuế trong CURR | Bị gọi chung là revenue mà thiếu định nghĩa |
| TAX_TXN | Số thuế có dấu của dòng trong CURR | Dùng tỷ lệ cố định tính lại dù nguồn đã có số |
| GROSS_TXN kỳ vọng | NET_TXN + TAX_TXN | Đổi nhãn NET_TXN thành gross mà không đổi công thức |
| CURR | Đơn vị của ba số tiền | Gắn nhãn USD lên số chưa chuyển đổi |
| POST_STATE | POSTED hoặc DRAFT theo fixture | Bỏ lọc rồi báo chỉ tiêu đã ghi nhận |

Với mô hình dùng làm fact, semantic metadata cần phản ánh đúng loại số đo và đơn vị. [SAP Help: Create a Fact to Contain Measurable Data](https://help.sap.com/docs/r/c8a54ee704e94e15926551293243fd1d/cloud/en-US/30089bd2aa754ab996a62cf5842ae60a.html) mô tả Semantic Usage Fact và các thuộc tính liên quan. Tuy nhiên, chọn Fact hoặc đặt tên cột dễ hiểu không tự chứng minh phép cộng và dữ kiện đầu vào đúng; phần đó phải được kiểm bằng case và hợp đồng.

### 4.3. Tên thuật ngữ và phạm vi sử dụng

Hai thuật ngữ do bài đề xuất:

- TERM_BILL_NET: tiền hóa đơn trước thuế, có dấu, trong đơn vị giao dịch, theo trạng thái và kỳ đã chốt.
- TERM_BILL_GROSS: tiền hóa đơn gồm thuế, cùng grain và phạm vi; gross = net + tax trong fixture này.

Không tạo một thuật ngữ “Doanh thu” quá rộng rồi liên kết cả A và B mà không ghi khác biệt. Nếu tổ chức có một thuật ngữ doanh thu đã được phê duyệt, cần làm rõ quan hệ với chỉ tiêu hóa đơn; không tự tuyên bố hóa đơn trước thuế bằng doanh thu ghi nhận theo mọi chuẩn kế toán.

## 5. Bộ chứng từ tổng hợp và số kiểm soát

### 5.1. Dữ kiện đủ để tự tính

Mọi dòng có SOURCE = SYN, CLIENT = 100, snapshot = S1. DOC và ITEM là chuỗi; bảng rút gọn ba cột hằng để dễ đọc. Khóa dòng dùng đủ các thành phần ở hợp đồng. Các amount là số tiền theo CURR, có hai số lẻ bằng 00; bảng hiển thị số nguyên cho gọn.

| LINE_ID | DOC | ITEM | COMPANY | FISC_YEAR | PERIOD | POST_STATE | CURR | NET_TXN | TAX_TXN |
|---|---|---|---|---:|---|---|---|---:|---:|
| L01 | I100 | 10 | A100 | 2026 | 011 | POSTED | USD | 1000 | 100 |
| L02 | I100 | 20 | A100 | 2026 | 011 | POSTED | USD | 200 | 20 |
| L03 | I101 | 10 | A100 | 2026 | 011 | POSTED | USD | -100 | -10 |
| L04 | I102 | 10 | A100 | 2026 | 011 | POSTED | USD | 0 | 0 |
| L05 | I103 | 10 | A100 | 2026 | 011 | POSTED | EUR | 300 | 60 |
| L06 | I104 | 10 | B200 | 2026 | 011 | POSTED | USD | 500 | 50 |
| L07 | I105 | 10 | B200 | 2026 | 011 | POSTED | USD | 150 | 15 |
| L08 | I106 | 10 | B200 | 2026 | 011 | POSTED | EUR | 200 | 40 |
| L09 | I107 | 10 | C300 | 2026 | 011 | POSTED | USD | 900 | 90 |
| L10 | I108 | 10 | A100 | 2026 | 012 | POSTED | USD | 700 | 70 |
| L11 | I109 | 10 | A100 | 2026 | 011 | DRAFT | USD | 400 | 40 |
| L12 | I110 | 10 | A100 | 2025 | 011 | POSTED | USD | 600 | 60 |

Phạm vi chính luôn là năm 2026, kỳ 011, POSTED, S1. U_A và U_AB là **persona mô phỏng đã được xác định phạm vi**, không phải tên tài khoản hay cấu hình cấp quyền thật. Người học chỉ tính các kết quả tổng hợp của fixture; không đăng nhập bằng hai tài khoản để mở rộng quyền.

### 5.2. Các tập khóa kỳ vọng

- U_A: L01–L05, 5 dòng, 4 chứng từ. I100 có hai dòng nên không được đếm 5 dòng thành 5 hóa đơn.
- U_AB: L01–L08, 8 dòng, 7 chứng từ.
- L09 không thuộc hai phạm vi chính; L10 sai kỳ; L11 chưa POSTED; L12 sai năm.

Việc ghi rõ dòng bị loại giúp phân biệt “khác ngữ nghĩa” với “khác phạm vi”. Khi B trả khác tiền nhưng cùng tập khóa, điều tra công thức hoặc ý nghĩa amount trước khi kết luận nó đọc thiếu chứng từ.

### 5.3. Bộ số chuẩn theo tiền tệ

| Persona | CURR | Dòng | Chứng từ trong nhóm | NET | TAX | GROSS |
|---|---|---:|---:|---:|---:|---:|
| U_A | USD | 4 | 3 | 1100 | 110 | 1210 |
| U_A | EUR | 1 | 1 | 300 | 60 | 360 |
| U_AB | USD | 6 | 5 | 1750 | 175 | 1925 |
| U_AB | EUR | 2 | 2 | 500 | 100 | 600 |

Trong fixture này mỗi chứng từ chỉ dùng một CURR. Không lấy việc số chứng từ các nhóm cộng lại bằng tổng làm quy tắc chung cho mọi loại dữ liệu; cần theo grain và hợp đồng nguồn.

Tự tính U_A/USD: net = 1000 + 200 − 100 + 0 = 1100; tax = 100 + 20 − 10 + 0 = 110; gross = 1210. U_A/EUR là 300 + 60 = 360. **Không cộng 1100 USD với 300 EUR thành một doanh thu 1400 không đơn vị.**

Đối với U_AB/USD, tổng dương của NET là 1850, tổng âm là −100, tổng trị tuyệt đối là 1950. Với GROSS, ba số tương ứng là 2035, −110 và 2145. Các kiểm tra này giúp giữ dấu nhưng vẫn không thay đối chiếu từng khóa.

### 5.4. Kết luận đúng về hai đối tượng

Với hợp đồng A và U_A, đầu ra 1100 USD/300 EUR phù hợp bộ số NET. Với hợp đồng B và cùng U_A, 1210 USD/360 EUR phù hợp bộ số GROSS. Không gọi B là lỗi số học chỉ vì khác A. Lỗi ban đầu là metadata gây nhầm và đường tiêu thụ có thể đã chọn sai hợp đồng.

Nếu báo cáo FIN_CTRL yêu cầu BILL_NET_1 nhưng dùng B, kết quả không đạt: chênh ở USD là +110 và EUR là +60 so với yêu cầu. Dùng nhãn “Doanh thu thuần” không làm hai khoản chênh đó biến mất. Cách sửa là chọn/khẳng định đúng đối tượng hoặc thay hợp đồng được chủ nghiệp vụ phê duyệt, không trừ bừa một tỷ lệ thuế ở báo cáo.

## 6. Sản phẩm mẫu: bộ hồ sơ chuẩn hóa NAME-06

### 6.1. Sổ đối tượng sau khi thống nhất trên giấy

Bài **không thực hiện** những thay đổi trong bảng. Đây là sản phẩm thiết kế để người có thẩm quyền xem xét và người kiểm thử có chuẩn nghiệm thu.

| Mã hồ sơ | Locator hiện có/đề xuất | Tên nghiệp vụ rõ nghĩa | Hợp đồng | Quyết định |
|---|---|---|---|---|
| OBJ_A | LAB_DSP_QA / FIN_CORE / V_NET_SALES | Doanh thu hóa đơn trước thuế | BILL_NET_1 | Giữ technical name đang được tiêu thụ; làm rõ nhãn và mô tả trong thay đổi được phê duyệt |
| OBJ_B | LAB_DSP_QA / COMM_BI / V_NET_SALES | Giá trị hóa đơn gồm thuế | BILL_GROSS_1 | Ghi cảnh báo tên kỹ thuật cũ gây nhầm; không coi đây là NET |
| OBJ_B_NEXT | LAB_DSP_QA / COMM_BI / F_BILL_GROSS_V1 | Giá trị hóa đơn gồm thuế | BILL_GROSS_1 | Đề xuất kế nhiệm khi cần giao diện có tên cột rõ và kế hoạch chuyển người tiêu thụ |

Không tự xóa B ngay sau khi có tên mới. Bản kế nhiệm mới chỉ là đề xuất. Nó phải có cột, logic, phạm vi quyền, liên kết tiêu thụ và bằng chứng tương đương đã kiểm trước khi xem là thay thế được B.

### 6.2. Ba quyết định thiết kế có lý do kiểm chứng

1. **Giữ định danh A trong phạm vi thay đổi hiện tại.** FIN_CTRL đã tham chiếu nó và hợp đồng NET không đổi. Lợi ích cần có là người đọc nhận ra đúng nghĩa; không cần phá tham chiếu chỉ để đổi tiền tố V_ thành F_. Bằng chứng phải giữ là locator A, output schema, version được xét và bộ số NET trước/sau.
2. **Tách B khỏi thuật ngữ NET ngay ở tài liệu và nhãn đề xuất.** Trên cùng năm khóa U_A, nó cho 1210 USD/360 EUR vì gồm thuế. Không thể dùng một caption giống A để biểu diễn hai hợp đồng khác nhau. Bằng chứng là từ điển NET/TAX/GROSS cùng kết quả từng dòng, không chỉ tổng.
3. **Tạo kế hoạch kế nhiệm riêng nếu cần sửa technical interface của B.** B_NEXT dự kiến xuất GROSS_AMOUNT_TXN thay vì cột AMOUNT mơ hồ. Đó là một thay đổi giao diện, cần mapping người tiêu thụ và nghiệm thu; không ghi là chỉ đổi tên trên catalog. Phiên bản hợp đồng vẫn BILL_GROSS_1 nếu ngữ nghĩa giữ nguyên, nhưng triển khai/locator là đối tượng khác.

### 6.3. Đầu ra đối chiếu phải đi kèm tên

| Điểm dùng | Hợp đồng cần | Locator cần xác minh | Kỳ vọng U_A | Kết luận trên thiết kế |
|---|---|---|---|---|
| FIN_CTRL | BILL_NET_1 | OBJ_A | 5 dòng/4 chứng từ; 1100 USD và 300 EUR | Chọn A; B không phải nguồn thay thế tương đương |
| COMM_VALUE | BILL_GROSS_1 | OBJ_B hoặc B_NEXT sau chuyển đổi được duyệt | 5 dòng/4 chứng từ; 1210 USD và 360 EUR | Cần ghi cột gross và không gọi là trước thuế |
| Bản so A/B | Hai hợp đồng khác nhau | Cả hai locator tách riêng | Cùng khóa nhưng khác tiền bằng TAX theo từng dòng | Sự khác biệt có chủ đích, không tự hòa số |

**Ngoại lệ:** nếu nhóm kinh doanh muốn “doanh thu” không đồng nhất với cả NET lẫn GROSS ở đây, hồ sơ chưa giải quyết được thuật ngữ đó. Chuyển câu hỏi cho chủ nghiệp vụ; không mở rộng định nghĩa của A để tiện dùng. Nếu không đủ quyền xem một phụ thuộc, ghi rõ giới hạn và nhờ chủ sở hữu cung cấp bằng chứng tối thiểu, không tự tìm đường truy cập khác.

### 6.4. Gói đầu ra và cửa chấp nhận đầu-cuối

Sản phẩm NAME-06 là sổ OBJ_A/OBJ_B/OBJ_B_NEXT ở mục 6.1, hợp đồng và từ điển cột ở mục 4, bảng số kỳ vọng ở mục 5, ma trận trách nhiệm ở mục 8 cùng hồ sơ kết luận đã điền ở mục 12.2. Chọn A cho FIN_CTRL giải quyết câu hỏi NET; đề xuất nhãn B và kế nhiệm B giải quyết khả năng nhận diện GROSS, không làm hai hợp đồng trở thành một. Mọi bằng chứng triển khai thực tế vẫn còn ở trạng thái chưa thực hiện.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| FIN_CTRL cần BILL_NET_1, U_A, 2026/011, POSTED, S1 | So OBJ_A với tập khóa và số tiền nguồn kỳ vọng | Đúng L01–L05, 5 dòng/4 chứng từ; 1100 USD và 300 EUR; mỗi khóa xuất hiện một lần. Ghi A là lựa chọn thiết kế, chưa ghi runtime PASS |
| Cùng phạm vi nhưng FIN_CTRL được nối vào OBJ_B | So công thức và amount theo từng khóa trước tổng | Từ chối thay thế NET bằng GROSS; chênh có dấu +110 USD và +60 EUR do TAX, không sửa bằng cách đổi caption hay trừ một tỷ lệ chung |
| Đề xuất chỉ làm rõ nhãn A, contract NET giữ nguyên | Rà locator, schema, biểu thức, phạm vi quyền và các consumer trong kế hoạch | Hồ sơ chấp nhận thiết kế khi không có thay đổi ngoài ý định; kiểm lại đủ khóa và bộ số NET trước/sau trên môi trường được phép mới có thể kết luận về thay đổi thật |
| B_NEXT đổi giao diện thành GROSS_AMOUNT_TXN nhưng chưa xác minh COMM_VALUE hoặc có vùng Unauthorized trong impact | Rà danh sách người tiêu thụ, mapping và giới hạn bằng chứng | Giữ đề xuất kế nhiệm ở trạng thái chưa chấp nhận chuyển; bàn giao đầu mối xác nhận tối thiểu, không xóa B hoặc tìm đường đọc ngoài quyền để đóng hồ sơ |

Mỗi hàng là một ca riêng. Nếu xuất hiện khóa trùng, thiếu NET/TAX cần cho measure hoặc snapshot không khớp, dừng cửa đối chiếu giá trị và giữ nguyên ngoại lệ; không loại dòng để làm tổng khớp. Khi TAX đều bằng 0, số NET/GROSS có thể bằng nhau nhưng vẫn phải giữ hai định nghĩa và nhóm chịu trách nhiệm về từng định nghĩa.

## 7. Kiểm impact và lineage trước khi thay đổi

### 7.1. Hướng truy vết của tình huống

Sơ đồ là thiết kế học tập, không phải ảnh chụp một tenant. Cạnh chấm thể hiện quan hệ tài liệu/trách nhiệm; không có nghĩa đó là một quan hệ native được sản phẩm tự thực thi.

```mermaid
flowchart TD
    S["Fixture S1: 12 dòng hóa đơn"] --> A["FIN_CORE: V_NET_SALES"]
    S --> B["COMM_BI: V_NET_SALES"]
    A --> FA["AM_BILL_CTRL"]
    FA --> FR["FIN_CTRL cần BILL_NET_1"]
    B --> BA["AM_BILL_VALUE"]
    BA --> BR["COMM_VALUE cần BILL_GROSS_1"]
    N["Đề xuất F_BILL_GROSS_V1"] --> M["Kế hoạch chuyển người tiêu thụ của B"]
    B -.-> M
    G["Sổ thuật ngữ NET và GROSS"] -.-> A
    G -.-> B
    O["Chủ ý nghĩa và chủ kỹ thuật đã chốt"] -.-> M
```

[SAP Help: Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html?q=impact+and+lineage+analysis) phân biệt Data Analysis, tập trung luồng dữ liệu, với Dependency Analysis, bổ sung liên hệ qua association và data access control. Có thể kiểm ở mức cột đối với loại đối tượng được hỗ trợ. Phạm vi nhìn thấy vẫn theo quyền; một chỗ hiện Unauthorized không chứng minh không có phụ thuộc phía sau.

### 7.2. Hồ sơ tác động không chỉ là danh sách tên

| Điểm cần kiểm | Ví dụ bằng chứng trong NAME-06 | Câu hỏi còn lại |
|---|---|---|
| Nguồn cột tiền | A.AMOUNT bắt nguồn NET_TXN; B.AMOUNT từ NET_TXN + TAX_TXN | Có biểu thức hoặc tầng khác chưa đọc được không? |
| Grain qua các tầng | Cùng khóa dòng trước mô hình tiêu thụ | Có join mô tả làm nhân dòng không? |
| Người dùng trực tiếp | Hai analytic model trong sơ đồ | Bản workbook nào giữ dữ liệu hoặc tham chiếu cũ? |
| Ràng buộc association/quyền | Ghi đúng phạm vi đã được duyệt | Kết luận của U_A có áp cho U_AB không? |
| Bản đang chạy | FIN_DEP_07/COM_DEP_03 của case | Nhãn trong thiết kế đã đồng bộ với bản được tiêu thụ chưa? |
| Điểm không quan sát được | Một consumer ngoài phạm vi của người kiểm | Ai chịu trách nhiệm xác nhận, chưa biết điều gì? |

Không lấy một hình lineage làm bằng chứng rằng số liệu đúng. Hình có thể chứng minh đường phụ thuộc được metadata mô tả, nhưng vẫn phải kiểm khóa, biểu thức và kết quả. Tương tự, việc không nhìn thấy một workbook trong sơ đồ không đủ kết luận không ai dùng đối tượng; cần đối chiếu sổ người tiêu thụ của đội theo phạm vi được phép.

### 7.3. Lập danh sách trước và sau

Với thay đổi nhãn A, danh sách kiểm gồm đúng A, AM_BILL_CTRL, FIN_CTRL, định nghĩa thuật ngữ và mô tả catalog liên quan. Với B_NEXT, cần thêm mapping cột AMOUNT → GROSS_AMOUNT_TXN, kế hoạch chuyển AM_BILL_VALUE và kiểm workbook COMM_VALUE. Không kéo AM_BILL_CTRL sang B_NEXT chỉ vì tên mới rõ hơn.

Nếu không xác minh đủ impact, phân loại “đã có đề xuất hợp đồng, chưa chấp nhận chuyển đổi”, không đánh dấu lỗi nhỏ còn lại. Một người tiêu thụ chưa được kiểm có thể là nơi quan trọng nhất của thay đổi.

## 8. Chủ sở hữu nghĩa, chủ kỹ thuật và người được cấp quyền không phải một

### 8.1. Ma trận trách nhiệm đề xuất của case

Các tên dưới đây là nhóm tổ chức giả lập. Không khẳng định SAP tự tạo những vai trò này hoặc một người được gán nhãn owner sẽ có thêm quyền trong hệ thống.

| Việc cần có quyết định | Nhóm quyết định cuối | Nhóm thực hiện/chuẩn bị | Nhóm cần xác nhận liên quan |
|---|---|---|---|
| Định nghĩa BILL_NET_1 | FIN_DOMAIN | FIN_STEWARD | FIN_REPORT |
| Định nghĩa BILL_GROSS_1 | COMM_DOMAIN | COMM_STEWARD | COMM_REPORT |
| Mapping cột, model và kiểm kỹ thuật A | FIN_MODEL | FIN_MODEL | FIN_DOMAIN khi đổi nghĩa |
| Mapping và kế nhiệm B | COMM_MODEL | COMM_MODEL | COMM_REPORT và COMM_DOMAIN |
| Chấp nhận phạm vi người xem | DATA_AUTHORITY | Nhóm quản trị được ủy quyền | Chủ báo cáo, người kiểm phù hợp |
| Kiểm dữ liệu nguồn bị thiếu/sai | SOURCE_OWNER | SOURCE_SUPPORT | Steward và domain chịu tác động |
| Mô tả catalog và thuật ngữ | Chủ thuật ngữ được thống nhất | CATALOG_STEWARD | Chủ mô hình và chủ nghiệp vụ |
| Đối chiếu báo cáo FIN_CTRL | FIN_REPORT | Người kiểm đã được duyệt | FIN_DOMAIN |

Mỗi quyết định cụ thể cần một đầu mối chịu trách nhiệm cuối, dù nhiều nhóm góp ý. “Finance và IT cùng chịu” chưa nói ai có quyền chốt khi một bên muốn đổi NET thành GROSS. Ghi vai trò dự phòng để việc bàn giao không ngừng lại khi một người nghỉ phép.

### 8.2. Sổ trách nhiệm phải gắn với đúng hợp đồng

Một dòng sở hữu tối thiểu trong hồ sơ NAME-06 gồm: locator, contract ID/version, nhóm quyết định nghĩa, nhóm vận hành mô hình, người thay thế theo quy trình, phạm vi trách nhiệm và mốc xác nhận. Nơi lưu cần được tổ chức cho phép. Không đặt email cá nhân hoặc thông tin nhạy cảm vào technical name để “luôn tìm được người”.

Ví dụ đã điền trên giấy:

```text
Hồ sơ: OWN-A-01
Đối tượng: LAB_DSP_QA / FIN_CORE / V_NET_SALES
Hợp đồng: BILL_NET_1
Chủ quyết định ý nghĩa: FIN_DOMAIN
Chủ kỹ thuật: FIN_MODEL
Điểm tiếp nhận vấn đề chất lượng: FIN_STEWARD
Chủ nguồn: SOURCE_OWNER, chỉ phần chứng từ đầu vào
Chủ tiêu thụ: FIN_REPORT cho FIN_CTRL
Hiệu lực trách nhiệm: từ 2026-12-01 theo tình huống học tập
Điểm chưa xác minh: quyền và cấu hình runtime của tenant thật
Trạng thái: hồ sơ thiết kế, không phải bản ghi cấp quyền
```

### 8.3. Khi người tạo rời nhóm

Bàn giao không phải chỉ thay một tên ở catalog. Người nhận cần biết đối tượng nào, hợp đồng nào, dữ liệu được phép lấy ở đâu, consumer nào phụ thuộc, ngoại lệ nào đang mở và lần đối chiếu gần nhất ở mốc nào. Người nhận xác nhận đủ khả năng tiếp quản trong phạm vi được duyệt; việc cấp hoặc thu hồi quyền vẫn do quy trình quản trị tương ứng quyết định.

Nếu nhóm kỹ thuật được bàn giao nhưng domain chưa đồng ý đổi định nghĩa, hợp đồng cũ vẫn là chuẩn của báo cáo hiện tại. Không suy việc “owner đã đổi” thành cho phép thay công thức hoặc mở rộng công ty đọc được.

## 9. Catalog và glossary giúp tìm hiểu, không tự sửa runtime

### 9.1. Cùng một asset có nhiều lớp mô tả

Theo [SAP Help: Enriching and Managing Catalog Assets](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/7ed60a094f2a464da6a8d75e5bfed9d5.html?locale=en-US), phần làm giàu asset được quản lý trong catalog và độc lập với nguồn. Sửa tên hoặc mô tả ở catalog không đồng nghĩa đã đổi tên hay logic đối tượng tại nguồn.

Vì vậy, case cần ghi ba trạng thái riêng:

| Lớp | Đề xuất cho A | Đề xuất cho B | Bằng chứng cần nếu thực hiện thật |
|---|---|---|---|
| Đối tượng nguồn/Data Builder | Nhãn trước thuế, technical name giữ nguyên | Nhãn gồm thuế, tên kỹ thuật cũ được giải thích | Metadata đúng locator, bản được xét |
| Catalog asset | Tên dễ tìm cùng định nghĩa NET | Tên dễ tìm cùng định nghĩa GROSS | Asset trỏ đúng nguồn, ngày metadata phù hợp |
| Glossary/quan hệ thuật ngữ | TERM_BILL_NET | TERM_BILL_GROSS | Quan hệ đúng asset/cột cần diễn giải |

Không đánh dấu cả ba lớp đã xong chỉ vì một trang tìm kiếm hiện nhãn mới. Một catalog còn mô tả cũ có thể khiến người dùng chọn nhầm; một catalog mới hơn nguồn có thể khiến người dùng tin logic đã đổi dù chưa thay đổi gì.

### 9.2. Định nghĩa thuật ngữ phải đủ ngắn để dùng và đủ rõ để kiểm

[SAP Help: Create and Manage Glossary Terms](https://help.sap.com/docs/SAP_DATASPHERE/aca3ccb4b2f84eb8b6154e8fd2812c0e/193336a4eba94c978c08fd2cee625a3e.html) mô tả việc định nghĩa thuật ngữ và liên kết với asset hoặc thành phần liên quan. Khi làm việc trong bối cảnh SAP Business Data Cloud, phải lưu ý hệ thống/formation nơi tạo và quản lý quan hệ theo hướng dẫn, không cho rằng mọi catalog view là cùng một chỗ để sửa.

Một mô tả học tập cho TERM_BILL_NET:

> Tổng số tiền trước thuế có dấu của các dòng hóa đơn thuộc phạm vi trạng thái và kỳ tài chính đã được xác định, theo từng tiền tệ giao dịch. Không đồng nhất với mọi khái niệm doanh thu kế toán và không tự quy đổi tiền tệ.

Mô tả là do case xây dựng, không phải trích định nghĩa kế toán của SAP. Cần gắn thêm contract ID và locator, bởi một định nghĩa hay vẫn có thể bị liên kết sai asset.

### 9.3. Ghi giới hạn khi chưa có catalog hoặc chưa đủ quyền

Có thể hoàn thành sổ định danh và hợp đồng trên giấy mà chưa truy cập catalog. Khi đó, trạng thái là “nội dung sẵn sàng rà soát, chưa cập nhật catalog”, không giả lập một lần publish thành công. Không yêu cầu cấp quyền rộng hơn chỉ để đóng việc; chuyển phần cấu hình cho người có trách nhiệm và quyền phù hợp.

## 10. Đổi nhãn, đổi giao diện và đổi nghĩa cần cách nghiệm thu khác nhau

### 10.1. Ma trận phân loại thay đổi

| Yêu cầu | Loại thay đổi | Điều cần giữ hoặc kiểm lại |
|---|---|---|
| Đổi caption A thành trước thuế | Mô tả/nhận diện | Locator, schema, logic, quyền và kết quả không bị đổi ngoài ý định |
| Sửa mô tả catalog của B | Metadata catalog | Không tuyên bố runtime đã đổi; kiểm asset trỏ đúng B |
| Thay cột AMOUNT của B bằng tên rõ | Giao diện tiêu thụ | Xem tác động cột và người tiêu thụ; lập kế nhiệm khi cần |
| Chuyển NET thành NET + TAX trong A | Đổi nghĩa | Không được coi là rename tương thích; cần hợp đồng và phê duyệt mới |
| Đổi người chịu trách nhiệm A | Tổ chức/trách nhiệm | Bàn giao nghĩa, kỹ thuật, ngoại lệ; quyền cấp riêng |
| Chuyển đối tượng sang space khác | Đổi locator/ranh giới | Kiểm tham chiếu, ownership, quyền, dữ liệu và consumer |
| Thêm quy đổi USD cho A | Đổi đại lượng | Cần đồng tiền đích, tỷ giá, ngày và chính sách; ngoài hợp đồng hiện tại |

### 10.2. Ba loại version không được gộp

- **Version đối tượng/repository:** bằng chứng lịch sử thiết kế và triển khai theo công cụ hỗ trợ. Tra đúng bản khi xem một thay đổi.
- **Version hợp đồng:** BILL_NET_1/BILL_GROSS_1 do đội quản trị trong case; diễn đạt kỳ vọng và mức tương thích nghiệp vụ.
- **Snapshot dữ liệu:** S1 hoặc S2; thay đổi dữ liệu đầu vào không tự có nghĩa version logic đã đổi.

[SAP Help: Creating an SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/81920e4d583f45fd8761c662d3c8abab.html?q=remote+table) mô tả thao tác lưu/triển khai và công cụ xem Version History. Trong bài, không thực hiện Deploy hoặc khôi phục version. Một ảnh lịch sử phiên bản không thay bằng chứng rằng báo cáo tiêu thụ đúng bản đang được chốt.

Nếu chỉ tên hiển thị thay đổi, contract BILL_NET_1 có thể giữ nguyên trong tình huống; mã revision tài liệu có thể tăng theo quy trình của đội. Nếu công thức chuyển sang gross, không giữ nguyên NET contract chỉ vì schema vẫn một cột số.

### 10.3. Kế nhiệm có điều kiện, không hứa xóa ngay

[SAP Help: Releasing Stable Views for Consumption](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/5b99e9bcb5964ab69b094215d285feb1.html?locale=de-DE&state=PRODUCTION&version=cloud) mô tả vòng đời release state và ràng buộc tương thích của view. Đây là cơ chế tùy chọn có điều kiện riêng, không đồng nghĩa status nghiệp vụ “đã duyệt” trong biên bản của đội. Không tự đánh dấu Released hoặc Deprecated chỉ để hoàn thành bài.

Với B_NEXT, kế hoạch trên giấy cần nêu: đối tượng cũ/mới, mapping cột, consumer chịu ảnh hưởng, bằng chứng tương đương GROSS, người chấp nhận, điều kiện dừng và xử lý khi chưa chuyển xong. Nếu view thực đã có release state, phải tuân thủ quy tắc sản phẩm và chính sách tổ chức; không thay bằng lịch bảy ngày tự đặt. Bài không yêu cầu xóa đối tượng hoặc thay trạng thái release nào.

## 11. Oracle cục bộ: kiểm ý nghĩa trước khi tin tên

Chương trình dưới đây dùng Node.js thuần, chỉ có dữ liệu tổng hợp trong bộ nhớ, không đọc file, không truy cập mạng và không thực thi SQL. Tiền được đổi sang cent nguyên trước khi cộng. Locator là chuỗi hồ sơ của bài; không phải đường kết nối.

Chương trình kiểm: bộ số cơ sở; cùng tên không có nghĩa cùng locator; B sai khi đưa vào hợp đồng NET; mất dòng 0; hai sai lệch bù nhau; khóa trùng; thiếu tiền; sai phạm vi; S2 khác S1; trường hợp tiền bằng nhau do thuế đều 0 nhưng hợp đồng vẫn không tương đương.

```javascript
"use strict";
const rows = [
  ["L01","I100","10","A100",2026,"011","POSTED","USD",1000,100],
  ["L02","I100","20","A100",2026,"011","POSTED","USD",200,20],
  ["L03","I101","10","A100",2026,"011","POSTED","USD",-100,-10],
  ["L04","I102","10","A100",2026,"011","POSTED","USD",0,0],
  ["L05","I103","10","A100",2026,"011","POSTED","EUR",300,60],
  ["L06","I104","10","B200",2026,"011","POSTED","USD",500,50],
  ["L07","I105","10","B200",2026,"011","POSTED","USD",150,15],
  ["L08","I106","10","B200",2026,"011","POSTED","EUR",200,40],
  ["L09","I107","10","C300",2026,"011","POSTED","USD",900,90],
  ["L10","I108","10","A100",2026,"012","POSTED","USD",700,70],
  ["L11","I109","10","A100",2026,"011","DRAFT","USD",400,40],
  ["L12","I110","10","A100",2025,"011","POSTED","USD",600,60]
].map(([id,doc,item,company,year,period,state,currency,net,tax]) => ({
  source:"SYN", client:"100", snapshot:"S1", id,doc,item,company,
  year,period,state,currency,
  netCents:net*100, taxCents:tax*100
}));
const personas={U_A:["A100"],U_AB:["A100","B200"]};
function scope(input, persona) {
  if (!personas[persona]) throw Error("UNKNOWN_PERSONA");
  return input.filter(r=>personas[persona].includes(r.company)
    && r.year===2026 && r.period==="011" && r.state==="POSTED");
}
const lineKey = r => JSON.stringify([
  r.source,r.client,r.company,r.year,r.doc,r.item
]);
const docKey = r => JSON.stringify([
  r.source,r.client,r.company,r.year,r.doc
]);
function measure(r, contract) {
  const values=contract==="BILL_NET_1" ? [r.netCents]
    : contract==="BILL_GROSS_1" ? [r.netCents,r.taxCents] : null;
  if (!values) throw Error("UNKNOWN_CONTRACT");
  if (values.some(x=>!Number.isSafeInteger(x))) throw Error("MISSING_OR_UNSAFE_MONEY");
  return values.reduce((a,b)=>a+b,0);
}
function output(input, contract) {
  return input.map(r=>({...r, amountCents:measure(r,contract)}));
}
function uniqueMap(input) {
  const map=new Map();
  for (const r of input) {
    if ([r.source,r.client,r.company,r.year,r.doc,r.item]
      .some(x=>x===null || x===undefined || x==="")) throw Error("INVALID_KEY");
    const k=lineKey(r);
    if (map.has(k)) throw Error("DUPLICATE_KEY");
    map.set(k,r);
  }
  return map;
}
function totals(input) {
  uniqueMap(input);
  const groups={};
  for (const r of input) {
    if (!Number.isSafeInteger(r.amountCents)) throw Error("MISSING_AMOUNT");
    if (!r.currency) throw Error("MISSING_CURRENCY");
    const g=groups[r.currency] ??= {rows:0,docs:new Set(),cents:0};
    g.rows++; g.docs.add(docKey(r)); g.cents+=r.amountCents;
  }
  return Object.fromEntries(Object.entries(groups).map(([c,g])=>[
    c,{rows:g.rows,docs:g.docs.size,cents:g.cents}
  ]));
}
function compare(expected, observed) {
  const e=uniqueMap(expected),o=uniqueMap(observed);
  const missing=[...e.keys()].filter(k=>!o.has(k));
  const extra=[...o.keys()].filter(k=>!e.has(k));
  const changed=[],deltaByCurrency={};
  for (const [k,a] of e) {
    const b=o.get(k); if (!b) continue;
    if (a.snapshot!==b.snapshot || a.period!==b.period
      || a.state!==b.state || a.currency!==b.currency) {
      changed.push({id:a.id,kind:"CONTEXT_OR_ATTRIBUTE"}); continue;
    }
    if (!Number.isSafeInteger(a.amountCents)
      || !Number.isSafeInteger(b.amountCents)) throw Error("MISSING_AMOUNT");
    const d=b.amountCents-a.amountCents;
    const g=deltaByCurrency[a.currency] ??= {signed:0,abs:0};
    g.signed+=d; g.abs+=Math.abs(d);
    if (d!==0) changed.push({id:a.id,kind:"AMOUNT",deltaCents:d});
  }
  return {pass:!missing.length&&!extra.length&&!changed.length,
    missing,extra,changed,deltaByCurrency};
}
function assert(ok,label) { if(!ok) throw Error(label); }
function expectError(fn,code) {
  let got=""; try { fn(); } catch(e) { got=e.message; }
  assert(got===code,"EXPECTED_"+code+"_GOT_"+got);
}
const aRows=scope(rows,"U_A"),abRows=scope(rows,"U_AB");
const netA=output(aRows,"BILL_NET_1"),grossA=output(aRows,"BILL_GROSS_1");
const netAB=output(abRows,"BILL_NET_1"),grossAB=output(abRows,"BILL_GROSS_1");
assert(aRows.length===5&&new Set(aRows.map(docKey)).size===4,"U_A_COUNTS");
assert(abRows.length===8&&new Set(abRows.map(docKey)).size===7,"U_AB_COUNTS");
assert(totals(netA).USD.cents===110000&&totals(netA).EUR.cents===30000,"NET_A");
assert(totals(grossA).USD.cents===121000&&totals(grossA).EUR.cents===36000,"GROSS_A");
assert(totals(netAB).USD.cents===175000&&totals(netAB).EUR.cents===50000,"NET_AB");
assert(totals(grossAB).USD.cents===192500&&totals(grossAB).EUR.cents===60000,"GROSS_AB");
const objects=[
 {label:"Doanh thu thuần",locator:"LAB_DSP_QA/FIN_CORE/V_NET_SALES",contract:"BILL_NET_1"},
 {label:"Doanh thu thuần",locator:"LAB_DSP_QA/COMM_BI/V_NET_SALES",contract:"BILL_GROSS_1"}
];
assert(objects.filter(x=>x.label==="Doanh thu thuần").length===2,"AMBIGUOUS_LABEL");
assert(new Set(objects.map(x=>x.locator)).size===2,"DISTINCT_LOCATORS");
const wrong=compare(netA,grossA);
assert(!wrong.pass&&wrong.deltaByCurrency.USD.signed===11000
 &&wrong.deltaByCurrency.EUR.signed===6000,"WRONG_CONTRACT");
const missingZero=netA.filter(r=>r.id!=="L04");
assert(totals(missingZero).USD.cents===totals(netA).USD.cents,"ZERO_TOTAL_SAME");
assert(compare(netA,missingZero).missing.length===1,"ZERO_KEY_MISSING");
const compensated=netA.map(r=>({...r,amountCents:r.amountCents
  +(r.id==="L01"?5000:r.id==="L02"?-5000:0)}));
const comp=compare(netA,compensated);
assert(!comp.pass&&comp.deltaByCurrency.USD.signed===0
 &&comp.deltaByCurrency.USD.abs===10000,"COMPENSATING_ERROR");
expectError(()=>totals([...netA,netA[0]]),"DUPLICATE_KEY");
expectError(()=>output(aRows.map(r=>r.id==="L02"?{...r,netCents:null}:r),"BILL_NET_1"),
 "MISSING_OR_UNSAFE_MONEY");
expectError(()=>output(aRows.map(r=>r.id==="L02"?{...r,taxCents:null}:r),"BILL_GROSS_1"),
 "MISSING_OR_UNSAFE_MONEY");
assert(compare(netA,netAB).extra.length===3,"WRONG_SCOPE");
const s2=netA.map(r=>({...r,snapshot:"S2"}));
assert(!compare(netA,s2).pass,"SNAPSHOT_MISMATCH");
const noTax=aRows.map(r=>({...r,taxCents:0}));
assert(compare(output(noTax,"BILL_NET_1"),output(noTax,"BILL_GROSS_1")).pass,"ZERO_TAX_VALUES_EQUAL");
assert(objects[0].contract!==objects[1].contract,"VALUES_DO_NOT_DEFINE_CONTRACT");
console.log(JSON.stringify({netA:totals(netA),grossA:totals(grossA),
 netAB:totals(netAB),grossAB:totals(grossAB),wrongContract:wrong.deltaByCurrency,
 compensated:comp.deltaByCurrency,checks:"PASS"},null,2));
```

Kết quả quan trọng dùng cent: NET U_A/USD = 110000, GROSS = 121000; chênh hợp đồng là 11000 cent USD và 6000 cent EUR. Ca bù trừ có signed delta USD = 0 nhưng abs delta USD = 10000 cent, tức 100 USD, nên không đạt. Không cộng delta của USD và EUR thành một số.

Oracle chỉ chứng minh các phép tính và biến thể đã định nghĩa. Nó không xác minh metadata, quyền, connector, repository history hoặc runtime của SAP Datasphere; người viết không được chuyển chữ PASS của chương trình thành chứng nhận tenant.

## 12. Bộ thử nghiệm thu cho hồ sơ tên và ý nghĩa

Mỗi ca bắt đầu từ fixture gốc, trừ khi hàng chỉ rõ biến thể. Không cộng dồn các sửa đổi làm mất khả năng giải thích nguyên nhân.

| Mã | Ca kiểm tra | Kỳ vọng và tiêu chí quyết định |
|---|---|---|
| N01 | Tìm bằng Business Name ban đầu | Có hai ứng viên; chưa chọn chỉ từ caption |
| N02 | Định danh đủ môi trường/space/technical name | A và B là hai đối tượng riêng; không trộn bằng chứng |
| N03 | U_A/BILL_NET_1 | 5 dòng/4 chứng từ, 1100 USD/300 EUR; đúng các khóa L01–L05 |
| N04 | U_A/BILL_GROSS_1 | Cùng khóa, 1210 USD/360 EUR; không gán nhãn trước thuế |
| N05 | U_AB/BILL_NET_1 | 8 dòng/7 chứng từ, 1750 USD/500 EUR |
| N06 | B được cắm vào FIN_CTRL | Không đạt contract NET, dù tên vẫn “Doanh thu thuần” |
| N07 | Chỉ đổi nhãn A trên thiết kế | Kỳ vọng locator/schema/logic/quyền và số tiền giữ nguyên; runtime chưa kiểm thì chưa ghi đạt |
| N08 | Chỉ sửa tên catalog B | Không kết luận Data Builder hoặc consumer đã đổi |
| N09 | Xóa L04 bằng 0 | U_A còn 4 dòng/3 chứng từ; tổng NET không đổi nhưng không đạt độ phủ |
| N10 | L01 tăng 50, L02 giảm 50 USD | NET tổng giữ nguyên; hai delta dòng, abs delta 100 USD, không đạt |
| N11 | Lặp thêm L01 | Khóa trùng, dừng đối chiếu dòng; không dùng DISTINCT amount để xóa |
| N12 | Thiếu NET hoặc TAX cần cho measure | Giữ ngoại lệ thiếu tiền; không coi 0 hoặc SUM phần biết là tổng đủ |
| N13 | Dữ liệu U_AB được so với kỳ vọng U_A | Ba khóa B200 thừa; không dùng lọc màn hình làm bằng chứng quyền nguồn |
| N14 | Chỉ snapshot đổi thành S2, số tiền chưa đổi | Khác ngữ cảnh, chưa phải một phép so cùng mốc |
| N15 | Mọi TAX của U_A bằng 0 trong ca độc lập | Giá trị NET/GROSS khớp tình cờ; contract vẫn khác, không gộp thuật ngữ |
| N16 | Đổi nhóm kỹ thuật phụ trách A | Bàn giao đã có người nhận; contract/quyền không tự đổi theo tên owner |

### 12.1. Tiêu chí chấp nhận ở mức hồ sơ

Một hồ sơ tên–nghĩa–chủ sở hữu đạt về thiết kế khi đủ định danh, định nghĩa không mâu thuẫn, trách nhiệm có người chốt, danh sách phụ thuộc và phép thử có kỳ vọng. Từng trường chưa xác minh phải nằm cạnh kết luận, không cất dưới một ghi chú khó thấy.

Một thay đổi runtime thật chỉ được chấp nhận sau khi người được phép kiểm đúng bản đã thay đổi, đúng danh tính/phạm vi, đối chiếu được output và xác nhận consumer liên quan. Bài này chưa có phần thực thi đó. Không ghi “đã đổi tên thành công” hoặc “đã chuyển consumer” khi mới có bảng kế hoạch.

### 12.2. Hồ sơ kết luận mẫu đã điền

```text
CASE_ID: NAME-06
Môi trường bằng chứng: thiết kế học tập, không có tenant thực
Câu hỏi FIN_CTRL: BILL_NET_1, U_A, 2026/011, POSTED, S1
Đối tượng được chọn: OBJ_A, FIN_CORE/V_NET_SALES
Bộ số kỳ vọng: 5 dòng, 4 chứng từ, 1100 USD và 300 EUR
Đối tượng bị loại cho FIN_CTRL: OBJ_B, COMM_BI/V_NET_SALES
Lý do loại: cùng khóa nhưng GROSS, lệch +110 USD/+60 EUR so với NET
Đề xuất nhãn A: Doanh thu hóa đơn trước thuế
Đề xuất nhãn B: Giá trị hóa đơn gồm thuế
Kế hoạch B_NEXT: riêng, chưa triển khai/chuyển tham chiếu
Chủ nghĩa: FIN_DOMAIN cho A; COMM_DOMAIN cho B
Chủ kỹ thuật: FIN_MODEL cho A; COMM_MODEL cho B
Kết quả phép tính fixture: đã kiểm cục bộ
Metadata nguồn/catalog, quyền, version và consumer thực: chưa kiểm
Kết luận: thống nhất thiết kế; chưa nghiệm thu thay đổi SAP runtime
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn asset đầu tiên có tên “Doanh thu thuần” | Caption không định danh môi trường/space/hợp đồng | Ghi locator, mở đúng metadata và so contract |
| Coi technical name giống nhau là cùng nguồn | Tên duy nhất trong space, không phải mọi space; nhầm A/B đổi NET thành GROSS | Giữ Space ID, môi trường và BILL_NET_1/BILL_GROSS_1 trong bằng chứng |
| Đổi caption AMOUNT thành “Trước thuế” | Nhãn không đổi biểu thức đang cộng TAX; FIN_CTRL vẫn lệch +110 USD/+60 EUR | Theo lineage cột và chọn đúng NET_TXN theo contract; so từng khóa trước tổng |
| Đổi tên catalog rồi thông báo mô hình đã sửa | Enrichment catalog độc lập với nguồn | Kiểm từng lớp nguồn, catalog và consumer |
| Trừ 10% tổng B để ra A | Fixture có USD/EUR với cấu phần thuế khác; 10% không thay định nghĩa | Dùng đúng NET_TXN và hợp đồng, không suy ngược tùy tiện |
| Dùng tổng khớp để gộp thuật ngữ | Khi TAX bằng 0 hoặc lỗi bù nhau, số có thể bằng mà nghĩa khác | Giữ định nghĩa và ca không suy biến để kiểm |
| Gắn người tạo thành chủ nghiệp vụ | Quyền thao tác không đồng nghĩa quyền chốt ý nghĩa | Lập rõ domain owner, steward, kỹ thuật, consumer |
| Đổi technical interface như thể sửa nhãn | Consumer có thể tham chiếu cột/đối tượng cũ | Lập kế nhiệm, mapping và thử hồi quy trước chuyển |
| Đưa tên người hoặc khách hàng vào Space ID | Metadata có thể xuất hiện trong công cụ giám sát | Dùng tên tổ chức không nhạy cảm và sổ liên hệ được phép |
| Không thấy dependency vì Unauthorized rồi coi không có | Phạm vi nhìn bị giới hạn; consumer chưa biết có thể bị hỏng khi chuyển giao diện | Ghi chưa biết, giữ cửa chuyển chưa đạt và nhờ chủ phụ thuộc cung cấp xác nhận tối thiểu |
| Thay NULL bằng 0 để hồ sơ đủ số | Xóa dấu vết dữ kiện chưa biết | Giữ lỗi thiếu và không công bố tổng đủ |
| Thêm ngày hoặc “FINAL” vào tên thay quản trị phiên bản | Không biết bản nào triển khai, contract nào dùng | Ghi riêng version đối tượng, contract và snapshot |

## Bài thực hành

### Bài 1. Chọn đúng đối tượng từ hai tên giống nhau

FIN_CTRL yêu cầu BILL_NET_1 cho U_AB. Viết locator cần xác minh, số dòng/chứng từ và hai tổng kỳ vọng. Nếu người khác đưa B với tên hiển thị giống A, giải thích vì sao chưa dùng được cho yêu cầu đó.

<details>
<summary>Gợi ý tự đối chiếu Bài 1</summary>

Chọn hồ sơ OBJ_A: LAB_DSP_QA / FIN_CORE / V_NET_SALES, đúng version và S1 còn cần xác minh khi có runtime. U_AB có L01–L08, 8 dòng/7 chứng từ; NET là 1750 USD và 500 EUR. B tính gross nên cho 1925 USD/600 EUR trong cùng phạm vi. Tên hiển thị bằng nhau không làm contract tương đương; không trộn hai currency để so một tổng chung.

</details>

### Bài 2. Lập yêu cầu đổi tên không làm đổi nghĩa

Đề nghị A dùng tên nghiệp vụ rõ nghĩa hơn, nhưng không thay logic hoặc technical name. Viết bốn điều phải giữ và ba bằng chứng sau thay đổi. Cho biết status của đề nghị khi chưa có tenant được phép kiểm.

<details>
<summary>Gợi ý tự đối chiếu Bài 2</summary>

Có thể đề xuất “Doanh thu hóa đơn trước thuế”. Giữ locator, schema/technical interface, biểu thức NET và phạm vi dữ liệu/quyền; contract BILL_NET_1 giữ nguyên trong case. Bằng chứng gồm metadata đúng bản, đối chiếu tập khóa/amount trước-sau theo S1, xác nhận đường tiêu thụ và mô tả liên quan. Nếu chỉ có thiết kế, ghi sẵn sàng rà soát/chưa kiểm runtime, không báo đã đổi tên thành công.

</details>

### Bài 3. Tổng bằng nhau nhưng kiểm dòng thất bại

Ở U_A/NET, một bản quan sát bỏ L04. Một bản khác giữ đủ dòng nhưng L01 tăng 50 và L02 giảm 50 USD. Với mỗi bản, nêu số đếm hoặc delta cần dùng và quyết định. Không cộng dồn hai biến thể.

<details>
<summary>Gợi ý tự đối chiếu Bài 3</summary>

Bản thiếu L04 còn 4 dòng/3 chứng từ; NET USD vẫn 1100 và EUR vẫn 300, nhưng thiếu khóa nên không đạt. Bản bù trừ vẫn đủ 5 dòng/4 chứng từ; signed delta USD bằng 0, abs delta USD bằng 100, hai khóa lệch nên không đạt. Không dùng việc net khớp để xác nhận ý nghĩa hoặc chất lượng từng dòng.

</details>

### Bài 4. Đổi cột B và chọn kế hoạch kế nhiệm

B đang xuất AMOUNT nhưng đội muốn GROSS_AMOUNT_TXN. Viết một kế hoạch ngắn phân biệt cập nhật catalog, giao diện mới và chuyển người tiêu thụ. Nêu một điều kiện dừng không được bỏ qua.

<details>
<summary>Gợi ý tự đối chiếu Bài 4</summary>

Catalog có thể mô tả rõ gross nhưng không thay cột runtime. Đề xuất B_NEXT = COMM_BI/F_BILL_GROSS_V1, mapping AMOUNT cũ sang GROSS_AMOUNT_TXN với cùng BILL_GROSS_1. Liệt kê AM_BILL_VALUE/COMM_VALUE, kiểm khóa/currency/amount/quyền, chuyển theo kế hoạch được duyệt và giữ trạng thái cũ khi chưa hoàn tất. Nếu chưa xác minh đủ consumer hoặc release-state constraints, dừng chuyển/xóa; không đẩy FIN_CTRL sang B_NEXT vì nó cần NET.

</details>

### Bài 5. Bàn giao owner mà không suy thành đổi quyền

FIN_MODEL được thay bằng một nhóm vận hành mới. Người tạo cũ cho rằng chỉ cần đổi tên người liên hệ trong catalog. Hãy viết sáu mục phải bàn giao và quyết định nào không thuộc nhóm kỹ thuật mới nếu chưa có phê duyệt.

<details>
<summary>Gợi ý tự đối chiếu Bài 5</summary>

Bàn giao locator/version, contract và từ điển cột, nguồn/snapshot, danh sách consumer/dependencies, ca thử/kết quả gần nhất, ngoại lệ và quy trình đầu mối hỗ trợ. Cần người nhận và vai trò dự phòng. Đổi định nghĩa NET thành GROSS thuộc quyết định chủ nghiệp vụ; cấp/thu hồi quyền theo DATA_AUTHORITY/quản trị được ủy quyền. Đổi một nhãn owner không tự cho phép các việc này.

</details>

### Bài 6. Đánh giá bằng chứng catalog và lineage

Catalog đã hiện nhãn mới cho A. Một ảnh lineage có vùng Unauthorized, còn workbook FIN_CTRL chưa được kiểm. Người phụ trách muốn ghi “toàn bộ chuẩn hóa hoàn tất”. Viết kết luận đúng giới hạn và hai việc cụ thể còn thiếu, không yêu cầu mở rộng quyền.

<details>
<summary>Gợi ý tự đối chiếu Bài 6</summary>

Chỉ xác nhận phần catalog hiển thị nhãn mới trên asset đúng locator nếu đã có bằng chứng đó. Chưa xác nhận metadata/runtime nguồn và đường FIN_CTRL; vùng Unauthorized là giới hạn quan sát, không phải chứng minh không có phụ thuộc. Cần chủ mô hình/space cung cấp xác nhận phụ thuộc tối thiểu và người kiểm được duyệt đối chiếu FIN_CTRL theo đúng contract, S1 và persona. Không tự đọc thêm vùng bị hạn chế hay công bố toàn bộ đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao locator cần cả môi trường và space dù technical name rất rõ?
2. Sửa tên asset trong catalog có sửa technical name ở nguồn không?
3. Nếu NET và GROSS bằng nhau trên một mẫu thuế 0, có thể gộp contract không?
4. Version hợp đồng khác snapshot ở điểm nào?
5. Người tạo đối tượng có mặc nhiên là chủ quyết định định nghĩa không?
6. Vì sao chọn Semantic Usage Fact không thay đối chiếu chứng từ?
7. Không nhìn thấy consumer trong lineage cho phép kết luận gì?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Technical name có phạm vi duy nhất trong space; môi trường khác vẫn có thể chứa đối tượng giống tên. Cần xác định đúng bản đang được tiêu thụ.
2. Không. Catalog enrichment là lớp metadata độc lập với nguồn. Phải kiểm từng lớp và không suy đã triển khai thay đổi nguồn.
3. Không. Đó là trường hợp dữ liệu tình cờ bằng; định nghĩa và hành vi khi có TAX vẫn khác. Phải giữ contract rõ nghĩa.
4. Contract mô tả quy tắc kỳ vọng; snapshot xác định mốc dữ liệu. Cùng contract có thể cho số khác khi dữ liệu đổi, còn cùng dữ liệu có thể cho NET/GROSS khác do contract.
5. Không. Người tạo là bằng chứng thao tác; chủ định nghĩa do tổ chức phân trách nhiệm. Quyền hệ thống và quyền quyết định nghiệp vụ phải được phân biệt.
6. Metadata phục vụ diễn giải mô hình, không chứng minh đủ khóa, đúng filter, đúng biểu thức hoặc currency. Cần bộ kiểm từ fixture hoặc dữ liệu được phép.
7. Chỉ có thể nêu chưa thấy trong phạm vi và kiểu phân tích đã dùng. Không khẳng định không tồn tại; cần xác nhận qua chủ phụ thuộc phù hợp và ghi giới hạn.

</details>

## Checklist nghiệm thu trước bàn giao

- [ ] Mỗi ứng viên có đúng môi trường, Space ID, technical name và loại đối tượng.
- [ ] Business Name, tên catalog và thuật ngữ không bị coi là một định danh duy nhất.
- [ ] BILL_NET_1/BILL_GROSS_1 ghi rõ grain, khóa, công thức, currency, kỳ, dấu và NULL.
- [ ] Số kiểm U_A và U_AB được tách theo USD/EUR; dòng 0 L04 còn trong độ phủ.
- [ ] Người quyết định ý nghĩa, kỹ thuật, chất lượng, nguồn và consumer có phạm vi trách nhiệm rõ.
- [ ] Thay đổi được phân loại: nhãn, catalog, interface, nghĩa, owner hay locator.
- [ ] Có danh sách phụ thuộc và ghi rõ phần không được phép quan sát.
- [ ] Kế hoạch B_NEXT không được mô tả như đã triển khai hoặc đã chuyển consumer.
- [ ] Version đối tượng, version contract và snapshot không bị gộp thành một trường “bản mới nhất”.
- [ ] Chưa chạy runtime hoặc chưa đủ bằng chứng thì giữ trạng thái chưa xác minh.

## Tổng kết

Một bộ tên thống nhất có giá trị khi người dùng chọn đúng đối tượng, hiểu đúng đại lượng và biết đúng người xử lý khi có thay đổi. Đích đến không phải mọi bảng có cùng tiền tố; đó là đường nối có thể kiểm từ tên nhìn thấy tới locator, contract, chứng từ và trách nhiệm.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để tra hành vi sản phẩm. Fixture, hợp đồng BILL_NET_1/BILL_GROSS_1, quy ước F_/D_/V1, mã bằng chứng và ma trận trách nhiệm là nội dung học tập tự xây dựng, không phải tiêu chuẩn bắt buộc của SAP. Các trang SAP Help được xác minh bằng nội dung lập chỉ mục chính thức khi trang tương tác không trả văn bản; SAP Learning đọc trực tiếp. Chọn đúng tài liệu cho phiên bản và loại đối tượng đang triển khai.

1. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): phạm vi duy nhất của tên trong space và quy ước đặt tên.
2. [SAP Help — Creating an SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/81920e4d583f45fd8761c662d3c8abab.html): Business Name, Technical Name, lưu/triển khai và Version History.
3. [SAP Help — Rules for Technical Names](https://help.sap.com/docs/SAP_DATASPHERE/0c3780ad05fd417fa27b98418535debd/982f9a30d4ab49c8b019cfaf3dc08391.html): quy tắc kỹ thuật theo loại đối tượng; không dùng một giới hạn chung cho mọi loại.
4. [SAP Help — Create a Space](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/bbd41b82ad4d4d9ba91341545f0b37e7.html?locale=en-US): Space ID và lưu ý tránh dữ liệu nhạy cảm trong tên.
5. [SAP Help — Create a Fact to Contain Measurable Data](https://help.sap.com/docs/r/c8a54ee704e94e15926551293243fd1d/cloud/en-US/30089bd2aa754ab996a62cf5842ae60a.html): Semantic Usage Fact và thuộc tính đối tượng liên quan.
6. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html?q=impact+and+lineage+analysis): luồng dữ liệu, dependencies, column analysis và giới hạn quyền quan sát.
7. [SAP Help — Enriching and Managing Catalog Assets](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/7ed60a094f2a464da6a8d75e5bfed9d5.html?locale=en-US): enrichment chỉ tại catalog, tách với nguồn.
8. [SAP Help — Create and Manage Glossary Terms](https://help.sap.com/docs/SAP_DATASPHERE/aca3ccb4b2f84eb8b6154e8fd2812c0e/193336a4eba94c978c08fd2cee625a3e.html): định nghĩa thuật ngữ và quan hệ với asset, lưu ý hệ thống quản lý quan hệ.
9. [SAP Help — Catalog Asset Details](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/afccc581146542c485a52563167e23cc.html?locale=en-US): phân biệt metadata nguồn và tên asset đã enrichment.
10. [SAP Help — Releasing Stable Views for Consumption](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/5b99e9bcb5964ab69b094215d285feb1.html?locale=de-DE&state=PRODUCTION&version=cloud): release state, ổn định giao diện và kế nhiệm; không thay biên bản chấp nhận nghiệp vụ.
