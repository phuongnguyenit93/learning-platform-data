# Ghi nhận khoảng thiếu của báo cáo chuẩn trước khi mở rộng

> Khoảng thiếu phải mô tả một kết quả nghiệp vụ chưa được đáp ứng trong đúng ứng dụng, edition, phiên bản và phạm vi dữ liệu đã kiểm tra. Không viết lại báo cáo chỉ vì số khác kỳ vọng: trước hết phải tách sai biến lọc, quyền, thời điểm dữ liệu và ngữ nghĩa chỉ tiêu khỏi phần thực sự cần mở rộng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập hồ sơ báo cáo chuẩn và bằng chứng kiểm tra đủ để người khác tái hiện một khoảng thiếu.
2. Phân loại một yêu cầu thành phần đã đáp ứng, vấn đề sử dụng/cấu hình/dữ liệu, khoảng thiếu đã xác nhận hoặc điều chưa đủ bằng chứng.
3. Đối chiếu chỉ tiêu, cấp chi tiết, ngày, tiền tệ và quyền trước khi đề xuất thêm trường hay phép tính.
4. Chọn hướng xử lý ít xâm lấn phù hợp bằng chứng về nguồn dữ liệu và khả năng mở rộng của đúng hệ thống.
5. Đặt tiêu chí nghiệm thu phần bổ sung cùng bộ kiểm thử bảo toàn kết quả chuẩn, nhận lại dữ liệu và phân quyền.

## 1. Khoảng thiếu là khoảng cách giữa hai hợp đồng

“Báo cáo chuẩn thiếu trường”, “muốn giống Excel cũ” và “tổng không khớp” chưa phải mô tả có thể giao để thiết kế. Phải biết người dùng cần nhận đầu ra nào, báo cáo hiện tại thực sự làm gì và điều kiện của phép so sánh.

| Hợp đồng yêu cầu | Hợp đồng đang kiểm tra |
|---|---|
| Chỉ tiêu và quyết định nghiệp vụ | Measure, công thức, phạm vi chức năng của app/query |
| Mỗi dòng, mỗi ô có ý nghĩa gì | Grain và cách tổng hợp của nguồn đang tiêu thụ |
| Công ty, kỳ, ledger, trạng thái, loại tiền | Tham số, bộ lọc và phạm vi quyền hữu hiệu |
| Mốc công bố và cách xử lý điều chỉnh | Dữ liệu hiện hành, ngày chạy và khả năng giữ bản chốt |
| Ai xem, truy nguồn, xuất hoặc sửa gì | Quyền theo đường tiêu thụ và app đích |
| Điều kiện đạt có thể tính độc lập | Chứng từ mẫu, số kiểm soát và bằng chứng chạy thử |

Một khoảng thiếu có giá trị phải chỉ ra **ô nào của hợp đồng yêu cầu chưa được đáp ứng**, không chỉ nêu công nghệ muốn dùng. “Cần CDS mới” là đề xuất giải pháp, chưa chứng minh vì sao nguồn hoặc query hiện có không đủ.

### 1.1. Bốn trạng thái khác nhau

- **ĐÃ ĐÁP ỨNG:** đúng ngữ nghĩa và đạt kiểm tra trong phạm vi đã nêu. Không suy rộng sang mọi công ty hay tài khoản.
- **VẤN ĐỀ CẦN SỬA:** lựa chọn ngày, variant, mapping dữ liệu, quyền hoặc cấu hình làm lệch kết quả. Phải giao đúng bên xử lý, không tự chuyển thành yêu cầu phát triển.
- **KHOẢNG THIẾU ĐÃ XÁC NHẬN:** yêu cầu đã chốt, đã kiểm tra lựa chọn chuẩn liên quan và có bằng chứng phần còn thiếu của phương án cụ thể.
- **CHƯA KẾT LUẬN:** chưa biết nguồn có trường đó không, chưa có quyền đọc tài liệu hoặc chưa thử đúng phiên bản. Đây là việc cần xác minh, không được tô thành “không hỗ trợ”.

Các trạng thái này áp dụng cho **từng yêu cầu**, không gắn một nhãn chung “không phù hợp” cho toàn bộ báo cáo. Một app có thể đã đáp ứng tổng doanh thu hiện hành nhưng chưa đáp ứng phân tích theo chi phí ngoài SAP hoặc bản chốt lịch sử.

### 1.2. Ranh giới của kết luận

Kết luận tốt: “Trong app/query đang dùng ở hệ kiểm thử X, với cấu hình và nguồn Y đã xác minh, chưa có chiều Z theo nghĩa tại ngày hạch toán; cần kiểm tra phương án mở rộng”. Kết luận quá mức: “SAP không có Z”.

SAP Fiori apps reference library hỗ trợ so sánh ứng dụng theo sản phẩm/phiên bản và xem ứng dụng kế nhiệm nếu có. Vì vậy, hồ sơ cần ghi đúng lựa chọn đã tra, không dùng chức năng của release khác làm bằng chứng cho hệ hiện tại. Xem [Comparing Apps in Different Product Versions](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/b7e71dc537a74ea2b2d6e6c1783dbacb.html).

## 2. Khóa baseline trước khi ghi một dòng gap

Baseline là bộ kết quả hiện tại đã hiểu đúng và có thể so lại sau thay đổi. Nó không phải ảnh chụp một ô tổng mà thiếu điều kiện chạy.

### 2.1. Hồ sơ tối thiểu của báo cáo chuẩn

| Nhóm | Cần ghi lại | Tại sao liên quan đến mở rộng |
|---|---|---|
| Đích kiểm tra | System/client hoặc tenant được phép, edition/release, ngày kiểm tra | Tránh thiết kế cho khả năng không tồn tại ở đích |
| Danh tính | App ID, query/provider thực tế, tên hiển thị, đường mở | Một tên màn hình có thể trỏ tới nội dung khác |
| Ngữ nghĩa | Chỉ tiêu, dấu, grain, tiền tệ, công thức tổng | Bổ sung chiều có thể làm đổi số thay vì chỉ đổi hình |
| Scope | Công ty, tài khoản, ledger, posting/date role, kỳ, trạng thái | Hai kết quả khác scope không chứng minh có gap |
| Người thử | User/role đại diện và phạm vi đã duyệt | Không dùng admin để kết luận quyền người nghiệp vụ |
| Thực thi | Variant, tham số hữu hiệu, thời điểm chạy, trạng thái thành công | Kết quả cũ sau lỗi chạy không phải kết quả mới |
| Đối chiếu | Tập khóa hoặc bằng chứng chi tiết phù hợp, subtotal và total | Tổng bằng nhau có thể che sai công ty hoặc mất cặp đảo |
| Giới hạn | Phân trang, giới hạn tải/xuất, zero suppression, kiểu dữ liệu | Dữ liệu không nhìn thấy chưa chắc không tồn tại |

Nếu công cụ không lộ trực tiếp tên provider cho người dùng, ghi phần chưa xác minh và người chịu trách nhiệm lấy bằng chứng. Không đoán tên CDS từ tên app. Nếu không có quyền lấy chi tiết, dùng người có thẩm quyền làm đối chiếu, không mở rộng quyền để thuận tiện kiểm thử.

### 2.2. Baseline phải có ca dễ làm sai

Trong nhóm chứng từ mẫu nên có dòng âm, chứng từ đảo, ít nhất hai công ty và một trường hợp biên ngày. Với nhu cầu mở rộng thêm dimension, thêm tình huống một khóa có nhiều bản master theo ngôn ngữ/hiệu lực để phát hiện nhân dòng. Với bản chốt, giữ thêm ví dụ điều chỉnh muộn.

Đây là dữ liệu kiểm thử được thiết kế theo chỉ tiêu, không phải hướng dẫn tạo giao dịch trong production. Mọi số trong các case dưới đây là giả định học tập, không phải kết quả đo trên một tenant SAP thật.

## 3. Chẩn đoán trước khi đề xuất thay báo cáo

Đi từ điều kiện có thể sửa mà không xây mới tới giới hạn thực sự của nguồn và phương án tiêu thụ. Không bỏ qua bước kiểm tra chỉ vì người yêu cầu đã đặt tên một giải pháp.

| Hiện tượng | Kiểm tra trước | Kết luận đúng có thể là |
|---|---|---|
| Tổng 180 nhưng người A chỉ thấy 80 | A được phép công ty nào; export nguồn có cùng quyền không? | 80 đúng cho A, không phải thiếu tính năng |
| Tháng 11 ra 195 thay vì 180 | Đang dùng ngày chứng từ hay ngày hạch toán? | Sai hợp đồng ngày/variant |
| Muốn xem thêm một thuộc tính | Trường đã có trong personalization/query/provider chưa; nghĩa và hiệu lực có đúng không? | Dùng khả năng hiện có, hoặc xác nhận gap về dữ liệu |
| Doanh thu tăng sau thêm tên khách hàng | Số đối tác khớp mỗi fact, ngôn ngữ và ngày hiệu lực | Sai join, không phải cần sửa công thức tiền |
| Bản chạy hôm nay khác bản ký tuần trước | Có posting hồi tố, thay master hoặc nguồn bổ sung không? | Hai mốc dữ liệu khác nhau; cần chính sách công bố |
| Không đi được từ ô tổng tới chứng từ | Mức tổng hợp, khóa điều hướng, target mapping và quyền app đích | Khoảng thiếu điều hướng hoặc cấu hình, không mặc nhiên thiếu dữ liệu |
| Muốn trừ chi phí từ hệ ngoài | Chủ sở hữu, giao diện được hỗ trợ, grain, kỳ, currency, quyền và SLA nguồn ngoài | Bài toán tích hợp/ngữ nghĩa mới, không chỉ thêm cột |
| Xuất file không bằng màn hình | Cùng tập hàng, phân trang, tổng phụ, đơn vị và thời điểm chưa? | Khác phạm vi/định dạng xuất |

Không “sửa” chênh lệch bằng cách cộng một khoản bù trên story hoặc loại hàng khó đối chiếu. Mọi thay đổi cần giữ đường giải thích từ nguồn đến chỉ tiêu.

### 3.1. Ba câu hỏi riêng cho trường còn thiếu

1. **Có dữ liệu không?** Giá trị đã được ghi nhận ở đối tượng nghiệp vụ nào, theo grain nào? Trường chưa được thu thập không thể xuất hiện đúng chỉ nhờ thêm cột.
2. **Có đường truy cập được hỗ trợ không?** Nguồn nào được phép dùng trong kiểu mở rộng dự kiến, với release/capability phù hợp? Tìm thấy tên view không đồng nghĩa được dùng cho mọi mục đích.
3. **Có đúng nghĩa và đúng lịch sử không?** Phân khúc khách hàng hiện hành khác phân khúc tại thời điểm ghi nhận. Một trường đã có nhưng sai nghĩa chưa đáp ứng yêu cầu.

View Browser cung cấp thông tin về loại view, dimension/measure, annotation và supported capabilities. Dùng thông tin đó làm bằng chứng lựa chọn nguồn; vẫn phải kiểm tra capability/release theo mục đích thực tế. Xem [View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html).

## 4. Viết gap register đủ để quyết định phạm vi

Mỗi gap nên có một câu kiểm chứng được, mã ổn định và bằng chứng liên kết. Không cần nhân một vấn đề thành mười dòng chỉ vì nó xuất hiện ở nhiều màn hình.

### 4.1. Mẫu một dòng có ích

| Trường | Nội dung cần có |
|---|---|
| Mã và yêu cầu | Người nào cần quyết định gì; đầu ra cụ thể |
| Hiện trạng chuẩn | App/query/release đã kiểm tra và kết quả quan sát |
| Kỳ vọng | Giá trị hoặc hành vi có thể kiểm độc lập |
| Bằng chứng | Bộ chọn hữu hiệu, chứng từ, ma trận quyền, tài liệu nguồn, log thử |
| Loại và trạng thái | Có/không phải gap; đã xác nhận hay còn câu hỏi |
| Phạm vi ảnh hưởng | Chỉ tiêu, công ty, kỳ, user, báo cáo downstream |
| Phương án đã loại | Vì sao cấu hình hoặc ứng dụng chuẩn khác không đủ cho yêu cầu này |
| Hướng xử lý đề xuất | Chưa phải cam kết triển khai nếu điều kiện nguồn chưa đủ |
| Điều kiện chặn | Dữ liệu, supported capability, giấy phép, quyền, test chưa có |
| Người xác nhận | Chủ nghiệp vụ, chủ nguồn, kiến trúc/quyền và vận hành phù hợp |
| Nghiệm thu/hồi quy | Cách chứng minh phần mới đúng và phần cũ không đổi |

“Không thấy trường X” chỉ mô tả quan sát. Để ghi “cần mở rộng nguồn”, phải bổ sung nơi đã tìm, thời điểm, quyền người tìm, bằng chứng từ schema/capability và ai xác nhận ngữ nghĩa cần có.

### 4.2. Luồng quyết định

```mermaid
flowchart TD
    A["Chốt đầu ra và tiêu chí"] --> B["Khóa edition, app và baseline"]
    B --> C["So ngày, scope, quyền và nguồn"]
    C --> D{"Vấn đề sử dụng hoặc dữ liệu?"}
    D -->|Có| E["Giao sửa đúng nguyên nhân rồi thử lại"]
    D -->|Không| F["Kiểm lựa chọn chuẩn và nguồn được hỗ trợ"]
    E --> C
    F --> G{"Bằng chứng đủ kết luận?"}
    G -->|Chưa| H["Ghi câu hỏi, owner và cổng chặn"]
    G -->|Đủ| I["Ghi gap xác nhận và phương án hẹp nhất"]
    I --> J["Chốt grain, quyền và tiêu chí hồi quy"]
    J --> K["Phê duyệt phạm vi thử nghiệm riêng"]
```

Chọn hướng “hẹp nhất” không có nghĩa luôn chọn key-user tool. Nếu yêu cầu thuộc dữ liệu ngoài, lịch sử hoặc nhiều nguồn, ép nó thành một query nhỏ có thể làm sai hợp đồng hơn phương án kho dữ liệu được thiết kế đầy đủ.

## 5. Sản phẩm mẫu: quyết định giữ báo cáo chuẩn và tách phần bổ sung

### 5.1. Bối cảnh và đầu ra cần quyết định

Doanh nghiệp giả định có hai công ty A và B. Nhóm quản trị muốn:

- Xem phát sinh doanh thu thuần tháng 11 theo Posting Date, ledger đã chốt, VND.
- Phân tích theo kênh bán có nghĩa tại thời điểm ghi nhận, không tự tái phân loại theo master hiện tại.
- Xem một chỉ tiêu mới `doanh thu thuần trừ cước giao hàng ngoài SAP` theo công ty và đơn hàng.
- Giữ được bản công bố đã ký và giải thích điều chỉnh sau đó.
- User U-A chỉ được A; U-B chỉ B; U-AB được cả hai; U-0 không được thấy dữ liệu của tập được bảo vệ.

Trong bộ hồ sơ học tập, SYS-01 ghi hệ TEST-C, SAP S/4HANA Cloud Public Edition 2602. `STD-A`, `Q-STD-A` và `P-STD-A` dưới đây là **nhãn giả định trong case**, không phải App ID hay CDS kỹ thuật của SAP. Một dự án thật phải thay chúng bằng định danh đã xác minh. Bài không tuyên bố một app cụ thể ở release đó có toàn bộ hành vi trong case.

### 5.2. Chứng từ và bộ số chuẩn R0

Sáu dòng doanh thu dưới đây đã được chuẩn hóa sang dấu kinh doanh: tăng doanh thu dương, đảo/giảm doanh thu âm. Đây chỉ là các dòng thuộc measure doanh thu, không phải toàn bộ bút toán cân bằng. Mỗi dòng có khóa nguồn đầy đủ; cột R1…R6 là nhãn để đọc bài, không thay khóa hệ/client/công ty/năm/chứng từ/dòng.

| Dòng | Công ty | Đơn hàng | Loại tác động | Doanh thu (triệu VND) | Kênh theo dữ kiện kiểm thử tại ghi nhận |
|---|---|---|---|---:|---|
| R1 | A | SO10 | Hóa đơn gốc | +100 | Direct |
| R2 | A | SO10 | Đảo R1 | −100 | Direct |
| R3 | A | SO10 | Hóa đơn thay thế | +90 | Partner |
| R4 | A | SO20 | Giảm doanh thu | −10 | Direct |
| R5 | B | SO30 | Hóa đơn | +80 | Direct |
| R6 | B | SO30 | Hóa đơn | +20 | Partner |

Tất cả sáu dòng đã posted, có cả Posting Date và Document Date trong tháng 11, cùng ledger và vai trò tiền tệ VND đã chốt. Mốc R0 là phạm vi nguồn hoàn chỉnh được giả định cho bài.

```text
A = 100 − 100 + 90 − 10 = 80
B = 80 + 20 = 100
Toàn phạm vi = 180 triệu VND, 6 khóa dòng
Direct = 100 − 100 − 10 + 80 = 70
Partner = 90 + 20 = 110
```

Nguồn vận chuyển bên ngoài có một khoản cước cho **mỗi khóa công ty–đơn hàng**, cùng kỳ và VND:

| Công ty | Đơn hàng | Cước (triệu VND) | Mã kiểm soát |
|---|---|---:|---|
| A | SO10 | 12 | C1 |
| A | SO20 | 1 | C2 |
| B | SO30 | 7 | C3 |

Chỉ tiêu mới theo định nghĩa học tập là doanh thu thuần trừ đúng ba khoản cước này. Nó **không phải** lợi nhuận kế toán hoặc margin chuẩn SAP; chưa có giá vốn và mọi loại chi phí khác.

| Công ty | Doanh thu | Cước riêng theo đơn hàng | Chỉ tiêu mới |
|---|---:|---:|---:|
| A | 80 | 13 | 67 |
| B | 100 | 7 | 93 |
| Tổng | 180 | 20 | 160 |

Nếu nối cước vào từng dòng R1…R6 rồi cộng, C1 bị tính ba lần, C3 hai lần. Tổng cước sai là `12×3 + 1 + 7×2 = 51`, chỉ tiêu sai thành `180−51=129`. Không sửa bằng `SUM DISTINCT` số tiền: hai đơn hàng khác nhau có thể có cùng cước hợp lệ. Phương án tổng hợp phải chốt grain chung hoặc quy tắc phân bổ có kiểm soát.

### 5.3. Bằng chứng kiểm tra báo cáo hiện tại

Trong ca thử giả định E01, Q-STD-A với Posting Date đúng và U-AB cho A=80/B=100/tổng 180. Trong E02, U-A cho 80, không cho dữ liệu B hay tổng 180. Cả hai đạt hợp đồng doanh thu và quyền tương ứng; việc U-A khác export của U-AB không phải gap.

E03 sử dụng variant cũ lấy Document Date. Có thêm R7 thuộc Posting Date tháng 12 nhưng Document Date tháng 11, doanh thu +15. Kết quả 195 không chứng minh Q-STD-A thiếu công thức; phải sửa hợp đồng ngày và chạy lại cùng bộ chọn.

E04 cho thấy danh sách dimension của query hiện tại không có kênh tại thời điểm ghi nhận. Hồ sơ nguồn chỉ cung cấp kênh hiện hành; chủ nguồn chưa xác nhận được đường dữ liệu lịch sử. Cột kênh trong bảng R0 là **oracle kiểm thử độc lập**, không phải bằng chứng production đã lưu cùng trường đó. Ghi gap nghiệp vụ và cổng chặn dữ liệu; không hứa custom query sẽ tự khôi phục được quá khứ.

E05 xác nhận cước C1…C3 thuộc nguồn ngoài, chưa có trong đường dữ liệu của Q-STD-A. Đây là phạm vi tích hợp và measure mới. E06 cho thấy màn hình hiện tại không được dùng làm kho lưu bản ký; yêu cầu R0 có danh tính/cutoff và chính sách điều chỉnh phải được thiết kế riêng.

### 5.4. Gap register đã điền

| Mã | Yêu cầu/hiện tượng | Kết luận theo bằng chứng case | Hướng xử lý và cổng chặn |
|---|---|---|---|
| G01 | U-A cần 80 nhưng so export toàn phạm vi 180 | Không có gap; đang so hai scope quyền | Giữ E02; dùng tham chiếu chỉ A |
| G02 | Variant trả 195 thay vì 180 | Vấn đề lựa chọn trường ngày | Chốt Posting Date, thử lại; không viết query mới vì ca này |
| G03 | Cần kênh tại ghi nhận, nguồn đang xét chỉ có kênh hiện hành | Gap ngữ nghĩa đã xác nhận cho phương án hiện tại; giải pháp chưa sẵn sàng | Chủ nguồn xác nhận dữ liệu lịch sử và khóa trước thiết kế |
| G04 | Cần doanh thu trừ cước ngoài SAP | Gap tích hợp/measure mới | Kiểm nguồn và quyền C1…C3; chốt grain, kỳ, tiền tệ, SLA, đối chiếu 160 |
| G05 | Cần giữ bản ký R0 khi có điều chỉnh hồi tố | Gap quản trị công bố so với cách chỉ đọc hiện hành trong case | Quyết định bản chốt/phiên bản và nơi lưu bằng chứng; không đổi lịch sử nguồn |
| G06 | Muốn sắp xếp theo một chiều đã có của query | Chưa cần mở rộng dữ liệu nếu capability/kiểm thử xác nhận | Thử chức năng được hỗ trợ, lưu cấu hình và bằng chứng |
| G07 | Không mở được chứng từ B bằng U-A | Hành vi quyền đúng theo yêu cầu | Không cấp quyền B để làm cho điều hướng “thành công” |
| G08 | Tìm thấy trường cùng tên ở view khác | Chưa đủ kết luận có thể tái dùng | Kiểm nghĩa, grain, release/capability, quyền và đường tiêu thụ |

G03…G05 không cho phép sửa chuẩn ngay. Chúng tạo **đầu vào cho quyết định giải pháp**, với người xác nhận và điều kiện đo được. G08 chưa được ghi “đã hỗ trợ”, cũng chưa được ghi “SAP không hỗ trợ”.

### 5.5. Phiếu quyết định bàn giao

| Mục | Nội dung chốt trong case |
|---|---|
| Giữ nguyên | Hợp đồng doanh thu hiện hành của STD-A: Posting Date, ledger, VND, sáu khóa R0, A=80/B=100/180 |
| Sửa không phát triển | Variant sai trường ngày và hướng dẫn đối chiếu theo quyền |
| Chưa cam kết | Kênh lịch sử cho tới khi chủ nguồn xác nhận tập dữ liệu/khóa và phạm vi sẵn có |
| Thử nghiệm tách biệt | G04: sản phẩm doanh thu–cước ở grain phù hợp, không thay measure chuẩn bằng 160 |
| Chủ chỉ tiêu | Xác nhận định nghĩa 180 và 160 là hai chỉ tiêu khác nhau |
| Chủ nguồn | Xác nhận thời gian, trạng thái, grain và tính đầy đủ của doanh thu/cước/kênh |
| Chủ quyền | Phê duyệt U-A/U-B/U-AB/U-0 cho cả bảng tổng, chi tiết và export |
| Cổng tiếp theo | Chỉ giao thiết kế thử nghiệm khi nguồn, quyền và supported interface đủ bằng chứng; chưa triển khai production |
| Hồi quy bắt buộc | Bộ số 180/80/100, tập khóa, đảo, nhận lại và phạm vi người dùng không bị đổi bởi phần bổ sung |

Ba quyết định thiết kế cốt lõi:

1. **Giữ measure chuẩn và measure mới tách biệt.** Người dùng vẫn đối chiếu được 180; measure 160 có nguồn cước và tên nghĩa riêng. Đổi nhãn “doanh thu” thành 160 làm mất khả năng giải thích.
2. **Không nối khác grain chỉ vì có trường SO.** Cước một đơn hàng không tự biến thành cước mỗi dòng kế toán. Điều kiện bảo toàn tổng và khóa là một phần nghiệm thu, không phải việc tối ưu sau.
3. **Để cổng chặn hiện ra trong hồ sơ.** Kênh lịch sử chưa có bằng chứng thì chưa có giải pháp đã chốt. Trường current không thay thế được dữ kiện tại ghi nhận.

### 5.6. Nhánh ngoại lệ: điều chỉnh sau R0

Sau bản công bố R0, có thêm R8 của A, posted hồi tố tháng 11, doanh thu −5, không phát sinh thêm cước. Bản hiện hành R1 hợp lệ có A=75/B=100/tổng 175; chỉ tiêu mới A=62/B=93/tổng 155 nếu C1…C3 giữ nguyên và cùng phạm vi.

Không sửa file R0 từ 180/160 thành 175/155 rồi gọi là tái lập. Phải giữ danh tính R0, cutoff và bằng chứng cũ; R1 có tập khóa mới, lý do chênh −5 và người chấp nhận. Khả năng xem số hiện hành đúng không đồng nghĩa đã đáp ứng yêu cầu lưu bản công bố lịch sử.

Các nhánh sai dưới đây độc lập, không cộng dồn:

- **Mất R2:** doanh thu bị tăng 100, thành 280. Phần mở rộng không được dùng cước để “bù” sai nguồn.
- **Nhận lại R3 cùng khóa/nội dung:** vẫn sáu khóa R0 và doanh thu 180; append sai thành 270. Đây không phải đơn hàng mới.
- **Sai mapping R6 từ B sang A:** A=100/B=80 vẫn tổng 180; không qua nghiệm thu phân bổ công ty.
- **Cước C3 chưa đến:** không công bố 160 như đã đầy đủ. Có thể hiện doanh thu 180 và trạng thái phần chi phí chưa hoàn chỉnh theo quy tắc được duyệt; không coi thiếu cước bằng 0.

## 6. Chọn hướng mở rộng mà không vượt bằng chứng

Mục tiêu của ghi gap là thu hẹp phạm vi cần thay, không mặc định tự viết một báo cáo lớn. Bảng sau là hướng khảo sát, không phải ma trận hỗ trợ cho mọi edition hay release.

| Tình huống sau xác minh | Hướng khảo sát | Phải chứng minh trước khi chốt |
|---|---|---|
| Có dimension/measure phù hợp trong query và UI hỗ trợ | Personalization, layout, variant hoặc chức năng runtime được hỗ trợ | Đúng ý nghĩa, giữ cấu hình, user thực tế dùng được |
| Nguồn được phép đã đủ nhưng cần cách tính/lọc/tổng hợp khác | Công cụ custom analytical query phù hợp hệ thống | Supported data source, công thức tổng, quyền, đường consumer và giới hạn |
| Trường cần thiết chưa được phơi bày cho nguồn/app | Data source extension/custom field khi business context và điểm mở rộng cho phép | Nguồn giá trị, propagation, publish, lịch sử, downstream và bảo vệ dữ liệu |
| Nghiệp vụ đòi logic không nằm trong tool key user | Developer extensibility thích hợp | Released object/API, lifecycle, ownership, kiểm thử và mô hình quyền |
| Nhiều nguồn/ngoài SAP hoặc lưu lịch sử riêng | Kiến trúc tích hợp/kho dữ liệu/side-by-side phù hợp | Giao diện được hỗ trợ, volume, latency, quyền, reconciliation, licensing và vận hành |

Tài liệu Public Edition về Custom Analytical Queries and Services mô tả khả năng tạo query từ data source, thêm dimension/measure, measure tính toán/hạn chế và filter. Danh sách đó không bảo đảm nguồn đã có mọi trường hoặc phép tính tùy ý đều được hỗ trợ. Kiểm tra tài liệu tương ứng với hệ triển khai, không áp tên app hay chức năng release mới cho một bản cũ. Xem [Custom Analytical Queries and Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html?locale=en-US&state=PRODUCTION&version=2608.500).

Custom Fields có khái niệm business context và data source extension. Khả năng thêm trường phụ thuộc đối tượng/điểm mở rộng cụ thể; nó không tự tạo lại giá trị cho các chứng từ quá khứ. Hồ sơ G03 phải có chiến lược dữ liệu trước khi người phát triển thêm cột. Xem [Custom Fields](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/latest/en-US/ce819b8557194ae0aa180ba4ac6a04de.html).

Side-by-side là một hướng mở rộng với kết nối qua API/event được SAP phát hành phù hợp. Trong case, đây chỉ là một lựa chọn khảo sát cho cước ngoài; chưa thể kết luận nên dùng SAP BTP, Datasphere, BW/4HANA hay một nội dung BDC chỉ từ ba dòng C1…C3. Nguồn, độ mới, giấy phép và năng lực vận hành vẫn là điều kiện quyết định. SAP tách việc trích xuất sang các consumer như BW hoặc Datasphere sang hướng dẫn Data Integration; không lấy khả năng gọi một API làm bằng chứng nguồn đó hỗ trợ mọi kiểu trích xuất hay delta. Với side-by-side extension, SAP còn yêu cầu dùng custom UI service thay vì UI service do SAP cung cấp; dịch vụ tiêu thụ và quyền của phần bổ sung phải được xác minh riêng. Xem [Side-by-Side Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2a17a3e1525f4f46a9c5156bd2d3bc87.html?locale=en-US).

## 7. Giao phần bổ sung kèm bộ hồi quy bảo vệ chuẩn

Không chỉ viết “sau mở rộng có thêm kênh”. Phải ghi cả những gì không được đổi và những gì phải bị từ chối.

| Mã thử | Đầu vào/hành động | Kết quả kỳ vọng của case |
|---|---|---|
| RG-01 | R0, U-AB, hợp đồng gốc | Sáu khóa, A=80/B=100/tổng 180, không đổi do mở rộng |
| RG-02 | R0, U-A và U-B | A=80 hoặc B=100; không tiết lộ công ty ngoài phạm vi |
| RG-03 | R0, U-0, bảng tổng/chi tiết/export | Không có dữ liệu được bảo vệ; không hé 180/160 qua total |
| RG-04 | Nhận lại R3 đúng khóa/nội dung | Không thêm dòng; vẫn 180, không 270 |
| RG-05 | Đối chiếu nguồn cước hoàn chỉnh C1…C3 | Cước 20, measure mới 160; A=67/B=93; không 129 |
| RG-06 | Chỉ có C1/C2, chưa có C3 | Phần tính mới bị chặn hoặc gắn trạng thái chưa đủ theo thiết kế; không kết luận cước B=0 |
| RG-07 | R8 đến sau R0 | Giữ R0; tạo/đối chiếu R1 doanh thu 175, measure mới 155 nếu đủ nguồn |
| RG-08 | Chiều kênh chưa có lịch sử đúng nghĩa | Không giả lập bằng current master rồi ghi đạt; giữ cổng chặn G03 |
| RG-09 | Đổi mapping R6 sang A nhưng giữ total | Phải FAIL vì A=100/B=80 khác 80/100 |
| RG-10 | Thay phiên bản/app kế nhiệm hoặc đối tượng phụ thuộc | Chạy lại các ca liên quan; hồ sơ cũ không tự chứng minh phiên bản mới đạt |

Với hiệu năng, ghi khối lượng đại diện, bộ chọn, đồng thời người dùng, điều kiện nguồn và ngưỡng do dự án thống nhất. Không lấy thử sáu dòng trong bài để cam kết độ trễ trên dữ liệu production. Một phép nối cho kết quả đúng nhưng tải không đạt vẫn cần quyết định trước khi mở rộng rollout.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết “SAP không hỗ trợ” vì người thử không thấy trường | Quyết định quá rộng dựa trên quyền/UI một người | Ghi app/release, nơi đã tìm, capability và câu hỏi còn mở |
| So U-A với export U-AB rồi đề nghị custom report | Xây mới để sửa một phép đối chiếu khác scope | So cùng phạm vi A và giữ ca quyền âm tính |
| Dùng Document Date 195 để bác Posting Date 180 | Gọi sai cấu hình là thiếu measure | Chốt date role, sửa variant và giữ bằng chứng cả hai lượt |
| Coi current master là lịch sử lúc ghi nhận | Phân tích quá khứ bị tái phân loại mà người đọc không biết | Tách hai yêu cầu; xác nhận nguồn/version/effective date |
| Thêm cước theo từng dòng doanh thu | Chi phí 20 thành 51, chỉ tiêu 160 thành 129 | Tổng hợp cùng grain hoặc dùng phân bổ đã duyệt và đối chiếu lại |
| Thay measure doanh thu chuẩn bằng số sau cước | Mất đối chiếu 180, người dùng hiểu sai chỉ tiêu mới | Giữ hai measure, tên nghĩa, nguồn và công thức riêng |
| Đánh dấu gap đã xong ngay khi thêm được cột | Trường có thể rỗng, sai đơn vị hoặc lộ dữ liệu | Kiểm giá trị, grain, scope, quyền, export và hồi quy |
| Ghi đè R0 bằng dữ liệu mới | Không giải thích được biên bản đã ký | Giữ bản công bố, cutoff và chênh lệch R1 với người xác nhận |
| Dùng quyền rộng để mọi ca điều hướng đều qua | Tạo rò rỉ nguồn hoặc số tổng | Kiểm cả đường được phép lẫn đường phải bị chặn |

## 9. Bài thực hành

### Bài 1. Phân loại bốn đề nghị

Trong một ca độc lập, hệ kiểm thử có tổng phát sinh A=60/B=40. U-A chỉ được A và thấy 60. Variant V-old lấy Document Date cho 115, còn Posting Date đã kiểm chứng cho 100. Một chiều tên profit center đã có trong query và chức năng sắp xếp được người thử xác nhận. Nguồn ngoài có chi phí chưa được tích hợp.

Lập bảng bốn dòng: hiện tượng, loại kết luận, bằng chứng cần giữ, hành động tiếp theo. Không đề nghị phát triển chung cho cả bốn hiện tượng. Nêu rõ ai phải xác nhận dữ liệu chi phí.

### Bài 2. Đặc tả một trường lịch sử

Người dùng muốn “phân khúc khách hàng lúc hạch toán”. Báo cáo đã có current segment; master của khách C thay từ Retail sang Wholesale vào tháng 12. Một fact tháng 11 của C có 100 triệu nhưng chưa có bằng chứng hệ nguồn lưu segment tại thời điểm fact.

Viết một gap record gồm yêu cầu, hiện trạng, trạng thái, hai câu hỏi về dữ liệu, người trả lời và điều kiện chấp nhận giải pháp. Nêu kết quả được phép công bố trước khi có nguồn lịch sử.

### Bài 3. Thêm chi phí khác grain

Ca độc lập có bốn dòng doanh thu: A/O1=+60, A/O1=−10, A/O2=+30, B/O3=+40 triệu. Cước theo đơn hàng: A/O1=5, A/O2=3, B/O3=4. Cùng kỳ, VND và nguồn hoàn chỉnh.

Tính doanh thu, cước và chỉ tiêu mới theo công ty/tổng. Tính kết quả sai nếu nối cước vào từng dòng rồi cộng. Viết hai tiêu chí hồi quy và một cách kiểm soát grain; không dùng khử trùng theo giá trị tiền.

### Bài 4. Phạm vi thay đổi và bản công bố

Bản R0 được ký có A=100/B=50/tổng 150 và năm khóa. Sau R0, nguồn có thêm dòng posted hồi tố của A=−10. Một người đề nghị sửa file R0 còn 140, cho user A xem luôn tổng 140 để thuận tiện và đánh dấu yêu cầu đã hoàn tất.

Viết phiếu quyết định tối đa tám dòng: phần giữ nguyên, phần tính lại, trạng thái công bố, ca thử quyền, hai bằng chứng và điều kiện được tiếp tục. Nêu tổng đúng của bản hiện hành và điều không được làm với R0.

## 10. Câu hỏi tự kiểm tra

1. Vì sao một trường có trong View Browser chưa đủ để ghi “gap đã được giải quyết”?
2. Khi nào 80 và 180 là hai kết quả cùng đúng, không phải lỗi báo cáo?
3. Vì sao tổng khớp sau thêm dimension chưa đủ để nghiệm thu?
4. Một custom field mới có tự khôi phục được giá trị lịch sử chưa ghi nhận không? Cần thêm bằng chứng gì?
5. Vì sao nên giữ measure chuẩn riêng khi bổ sung doanh thu trừ cước ngoài SAP?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Bảng có thể ghi như sau:

| Hiện tượng | Kết luận | Bằng chứng | Hành động |
|---|---|---|---|
| U-A thấy 60 thay vì 100 | Đúng theo quyền A | Scope được duyệt, kết quả A=60, không lộ B=40 | Dùng tham chiếu A khi đối chiếu |
| V-old cho 115 | Sai date role/variant so hợp đồng Posting Date | Hai bộ chọn hữu hiệu và số 100/115 | Sửa lựa chọn; không xây report chỉ vì ca này |
| Muốn sắp xếp theo tên PC đã có | Đã có khả năng theo ca thử | Trường query và cấu hình sắp xếp đã chạy | Lưu hướng dẫn/cấu hình, hồi quy theo user |
| Cần trừ chi phí ngoài | Gap nguồn và measure | Chủ nguồn, giao diện, grain, kỳ/currency và trạng thái đầy đủ | Chủ nghiệp vụ/chủ nguồn chi phí xác nhận trước thiết kế tích hợp |

**Bài 2.** Một gap record có thể bàn giao:

| Trường | Nội dung của G-HIST-01 | Người trả lời hoặc xác nhận |
|---|---|---|
| Yêu cầu | Segment của khách C tại thời điểm hạch toán cho fact tháng 11 trị giá 100 triệu | Chủ chỉ tiêu xác nhận cần góc nhìn lịch sử, không phải current |
| Hiện trạng | Query hiện có current segment; master đổi Retail sang Wholesale trong tháng 12, chưa có bằng chứng nguồn lưu segment của fact tháng 11 | Chủ nguồn và người kiểm tra provider xác nhận bằng schema, mapping và dữ liệu mẫu |
| Trạng thái | Gap ngữ nghĩa của phương án hiện tại; giải pháp chờ xác minh nguồn, chưa cam kết chỉ thêm custom field | Chủ nghiệp vụ/chủ giải pháp chấp nhận phạm vi còn mở |
| Câu hỏi nguồn 1 | Nguồn nào lưu segment tại thời điểm hạch toán hoặc lịch sử thay đổi đủ để tái dựng, và phủ được những kỳ nào? | Chủ nguồn khách hàng và chủ nguồn chứng từ cung cấp dữ liệu/bằng chứng |
| Câu hỏi nguồn 2 | Khóa nào liên kết lịch sử với fact và dùng mốc hiệu lực nào; xử lý đổi giá trị, khoảng trống hoặc chồng hiệu lực ra sao? | Chủ nguồn cùng người thiết kế dữ liệu xác nhận mapping và quy tắc thời gian |
| Điều kiện chấp nhận | Có nguồn được phép sử dụng, khóa/mốc hiệu lực được duyệt và ca fact trước/sau đổi master; số tiền 100 không đổi, mỗi fact khớp đúng một phân khúc hoặc có ngoại lệ rõ ràng | Chủ chỉ tiêu, chủ nguồn và chủ quyền xác nhận bằng kết quả đối chiếu |
| Công bố trước khi đủ nguồn | Chỉ công bố 100 theo chỉ tiêu đã kiểm chứng, hoặc current segment với nhãn đúng và phê duyệt riêng; không gọi Wholesale là segment tháng 11 đã xác nhận | Chủ công bố chịu trách nhiệm quyết định giới hạn |

Bảng giữ hai điều khác nhau: đã xác nhận **khoảng thiếu ngữ nghĩa** không có nghĩa đã xác nhận **cách lấp khoảng thiếu**. Dữ kiện master từng là Retail cũng chưa đủ để gán cho mọi fact tháng 11 nếu chưa biết đầy đủ khóa và hiệu lực.

**Bài 3.** A có doanh thu 80, cước 8, measure 72; B có doanh thu 40, cước 4, measure 36. Toàn phạm vi doanh thu 120, cước 12, measure 108. Join sai lặp cước O1 hai lần: cước 17, measure 103; A bị tính cước 13, measure 67. Đối chiếu đồng thời dòng/khóa fact và các khóa chi phí; tổng hợp revenue theo công ty–đơn hàng trước khi ghép cước phù hợp, hoặc chứng minh phân bổ nếu cần grain khác. Hai ca hồi quy tối thiểu: doanh thu vẫn A=80/B=40/120 sau bổ sung; measure mới A=72/B=36/108 khi đủ ba khoản cước. Bổ sung ca replay giữ nguyên các khóa và số sẽ mạnh hơn chỉ kiểm total.

**Bài 4.** Một phiếu đáp án:

1. Giữ R0 năm khóa, A=100/B=50/150 và biên bản/cutoff đã ký; không chỉnh đè để giả vờ đó là số cũ.
2. Bản hiện hành R1 có sáu khóa, A=90/B=50/tổng 140 nếu không có thay đổi khác.
3. Ghi nhận chênh −10 và tình trạng R1 chờ xác nhận công bố theo quy trình.
4. User A chỉ được kết quả 90 và chi tiết A phù hợp quyền; không mở tổng 140 nếu ngoài phạm vi đã duyệt.
5. Bằng chứng thứ nhất là dòng posted hồi tố với khóa và phạm vi ngày/ledger/currency khớp.
6. Bằng chứng thứ hai là bảng nguồn–đích và subtotal 90/50/140 cùng danh tính lượt chạy.
7. Chủ chỉ tiêu/chủ công bố xác nhận cách tái lập, giữ R0 và công bố R1; chủ quyền xác nhận ca A và ca từ chối.
8. Chỉ tiếp tục khi đủ bằng chứng nguồn, hồi quy và quyền; không đánh dấu hoàn tất từ một file sửa tay.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

**Câu 1.** Phải kiểm nghĩa, grain, trạng thái release/capability, đường tiêu thụ, quyền và giá trị thực tế. Tìm thấy tên trường chỉ là một manh mối về nguồn, chưa chứng minh đầu ra được đáp ứng.

**Câu 2.** Trong case R0, U-A được A thấy 80; U-AB được A+B thấy 180. Hai kết quả đúng nếu đều dùng đúng hợp đồng ngày, measure và thời điểm. So chúng như cùng scope mới là sai.

**Câu 3.** Các sai lệch có thể bù nhau; mất cặp +100/−100 vẫn không đổi tổng. Cần kiểm tập khóa/grain, subtotal, phân bổ và phạm vi quyền bên cạnh total.

**Câu 4.** Không tự khôi phục chỉ nhờ định nghĩa trường. Phải có nguồn giá trị lịch sử, khóa, mốc hiệu lực/quy tắc tái dựng được duyệt và bằng chứng kiểm thử. Nếu không có, giữ khoảng thiếu hoặc giới hạn phạm vi công bố.

**Câu 5.** Hai measure có định nghĩa và nguồn khác nhau. Giữ 180 giúp bảo toàn đối chiếu doanh thu chuẩn; 160 giải thích thêm bằng cước 20. Trộn chúng làm người đọc không biết số thay đổi do nguồn được cập nhật hay do định nghĩa chỉ tiêu mới.

</details>

## 12. Checklist nghiệm thu hồ sơ khoảng thiếu

- [ ] Đã ghi đúng edition/release và danh tính app/query thực tế, không dùng tên phỏng đoán.
- [ ] Yêu cầu nêu đầu ra/quyết định và chủ xác nhận, không chỉ tên công nghệ muốn xây.
- [ ] Baseline có measure, dấu, grain, ngày, ledger, kỳ, currency và trạng thái rõ ràng.
- [ ] Tham số/variant hữu hiệu và danh tính lần chạy được lưu để tái lập.
- [ ] Có tham chiếu nguồn phù hợp quyền và cả subtotal lẫn total.
- [ ] Đã phân biệt vấn đề quyền, cấu hình, dữ liệu với gap chức năng/ngữ nghĩa.
- [ ] Trường mới có nguồn giá trị, ngữ cảnh, hiệu lực và supported capability được xác minh.
- [ ] Mọi phần chưa đủ bằng chứng có owner/cổng chặn, không bị ghi thành kết luận chắc chắn.
- [ ] Khác grain và quan hệ một-nhiều có quy tắc bảo toàn số hoặc phân bổ được duyệt.
- [ ] Có ca đảo, nhận lại, dòng âm và sai phân bổ nhưng tổng vẫn đúng.
- [ ] Quyền bảng tổng, chi tiết, điều hướng và export được thử bằng user đại diện, có ca từ chối.
- [ ] Có quyết định riêng cho bản chốt/điều chỉnh và bộ hồi quy trước khi giao thay đổi tiếp theo.

## 13. Ghi nhớ

Giá trị của gap register không nằm ở số dòng yêu cầu phát triển. Nó nằm ở việc chỉ ra **chuẩn đã đáp ứng gì, phần nào chưa đáp ứng, bằng chứng nào đủ, ai xác nhận và phần cũ được bảo vệ ra sao**. Với dữ liệu SAP, ngày, dấu, grain, quyền và lịch sử thường quyết định câu trả lời trước khi cần một dòng mở rộng.

## Tài liệu tham khảo

Các tài liệu dưới đây là nguồn SAP chính thức đã đối chiếu cho các khái niệm sản phẩm trong bài. Một số trang mặc định mở bản mới; chọn đúng tài liệu theo edition/release của hệ cần triển khai. Các hồ sơ và số trong case là dữ liệu học tập tự tạo, không phải kết quả SAP chứng nhận.

1. [SAP Fiori Apps Reference Library — Comparing Apps in Different Product Versions](https://help.sap.com/docs/SAP%20Fiori%20Apps%20Reference%20Library/187a50cf8191418ab7b52505fcef1789/b7e71dc537a74ea2b2d6e6c1783dbacb.html): tra phạm vi sản phẩm/phiên bản và ứng dụng kế nhiệm trước khi kết luận một chức năng còn hay thiếu.
2. [SAP S/4HANA Cloud Public Edition — View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): kiểm thông tin CDS, dimension/measure, annotation, supported capabilities và trạng thái liên quan.
3. [SAP S/4HANA Cloud Public Edition — Custom Analytical Queries and Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html?locale=en-US&state=PRODUCTION&version=2608.500): tham chiếu khả năng query/data source, filter và measure của tài liệu 2608; không coi đó là bằng chứng tenant 2602 tự có cùng tool/capability.
4. [SAP S/4HANA Cloud Public Edition — Custom Fields](https://help.sap.com/docs/r/0f69f8fb28ac4bf48d2b57b9637e81fa/latest/en-US/ce819b8557194ae0aa180ba4ac6a04de.html): tra business context, trường mở rộng và data source extension trước khi thiết kế thêm trường.
5. [SAP S/4HANA Cloud Public Edition — Key User Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/3ccb50e724b045508fea8b2cf1774b2b.html): xác định phạm vi công cụ key user và các điểm cần kiểm chứng theo loại mở rộng.
6. [SAP S/4HANA Cloud Public Edition — Side-by-Side Extensibility](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/2a17a3e1525f4f46a9c5156bd2d3bc87.html?locale=en-US): hiểu hướng mở rộng tách rời và kết nối qua API/event được phát hành, không suy ra quyền truy cập trực tiếp tùy ý.
7. [SAP ABAP Cloud — Analytical Use Cases: Initial Considerations](https://help.sap.com/docs/abap-cloud/abap-cloud/analytical-programming-model-aspect): tham chiếu mô hình phân tích và vai trò xử lý measure; hỗ trợ thảo luận ranh giới nguồn–model–consumer khi khảo sát giải pháp.
