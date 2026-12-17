# Chi phí đào tạo, thay thế nhân sự tham gia dự án và hỗ trợ sau triển khai

## 1. Vì sao ba nhóm chi phí này quyết định khả năng triển khai ERP?

Trong dự án **ERP_IMPLEMENTATION**, ngân sách không dừng ở giấy phép phần mềm, tư vấn cấu hình hay phát triển tích hợp. Mục tiêu của triển khai ERP là đưa quy trình mới vào vận hành ổn định: người dùng phải làm việc được trên hệ thống, nghiệp vụ thường ngày vẫn được duy trì khi nhân sự chủ chốt tham gia dự án, và sự cố sau ngày chạy chính thức (*go-live*) phải có người xử lý.

Ba nhóm chi phí thường bị đánh giá thấp là:

1. **Đào tạo và chuyển giao năng lực:** chuẩn bị tài liệu, môi trường thực hành, giảng viên, các đợt học và đánh giá mức sẵn sàng của người dùng.
2. **Bố trí người thay thế hoặc hỗ trợ công việc thường nhật (*backfill*):** bổ sung nguồn lực khi nhân sự nghiệp vụ được điều động sang khảo sát chênh lệch (*fit–gap*), làm sạch dữ liệu, kiểm thử, diễn tập chuyển đổi và hỗ trợ triển khai.
3. **Hỗ trợ sau triển khai:** duy trì đội hỗ trợ tăng cường (*hypercare*), tiếp nhận và phân loại sự cố, sửa lỗi, giám sát giao diện, đối soát dữ liệu, chuyển giao vận hành và tiếp tục hỗ trợ sau khi kết thúc hypercare.

Nếu cắt giảm hoặc quên lập ngân sách cho các khoản này, dự án có thể hoàn thành cấu hình kỹ thuật nhưng vẫn thất bại khi sử dụng thực tế: người dùng nhập sai, tồn kho lệch, đơn hàng bị tắc ở giao diện tích hợp, nhân sự kế toán không kịp khóa sổ hoặc không ai chịu trách nhiệm xử lý lỗi khi nhà tư vấn rút đi.

**Kết quả học tập:** người học có thể lập dự toán có cơ sở cho ba nhóm chi phí; phân biệt chi tiền thực tế, phân bổ công lao động nội bộ và chi phí cơ hội; tổ chức nhân sự dự phòng theo từng giai đoạn; xác định phạm vi hỗ trợ sau go-live; tính dự phòng, theo dõi phát sinh và chuẩn bị bằng chứng nghiệm thu ngân sách.

## 2. Chốt phạm vi, thời gian và nguyên tắc tính chi phí trước khi lấy báo giá

Đầu tiên, lập đường thời gian dự án ERP theo các mốc có ảnh hưởng trực tiếp đến nguồn lực:

| Giai đoạn | Nhu cầu đào tạo | Nhu cầu người thay thế | Nhu cầu hỗ trợ |
|---|---|---|---|
| Khảo sát, thiết kế và fit–gap | Định hướng cho chủ quy trình, đào tạo nhóm nòng cốt về phạm vi giải pháp. | Thay phần việc thường nhật cho người tham gia workshop, duyệt yêu cầu. | Đội dự án hỗ trợ giải đáp quy trình, chưa phải đội vận hành ERP. |
| Cấu hình, tích hợp và di chuyển dữ liệu | Đào tạo thực hành cho người dùng chủ chốt; chuẩn bị tài liệu theo vai trò. | Bù công việc cho người đối chiếu dữ liệu, chuẩn hóa mã, xác nhận quyền. | Chuẩn bị quy trình tiếp nhận lỗi và chuyển giao kiến thức. |
| Kiểm thử liên phòng ban và diễn tập chuyển đổi | Đào tạo người dùng cuối; diễn tập thao tác và các tình huống ngoại lệ. | Bù công việc cho nhân sự tham gia UAT, kiểm kê, khóa số dư và diễn tập. | Bố trí đầu mối kiểm thử, vận hành và hỗ trợ tại thời điểm cutover. |
| Go-live và hypercare | Hướng dẫn tại chỗ, bổ sung học phần khi phát hiện lỗi thao tác. | Bổ sung ca trực nếu người dùng chủ chốt đang hỗ trợ các đơn vị khác. | Tăng cường trực xử lý P1/P2, dữ liệu, tích hợp, hiệu năng và kiểm soát. |
| Vận hành ổn định | Đào tạo nhân sự mới, học bổ sung, cập nhật tài liệu. | Trả nhân sự về nhiệm vụ thường xuyên khi có thể. | Chuyển về mô hình hỗ trợ thường xuyên (*business as usual – BAU*) và bảo trì theo hợp đồng. |

Cần ghi thống nhất **đơn vị tính** (VND, ngày công, giờ công, tháng tương đương toàn thời gian – *FTE-month*), giai đoạn dự toán, ngày bắt đầu và kết thúc từng dịch vụ, đơn giá, giả định về thuế, số cơ sở, số ca làm việc và mức độ thuê ngoài. Không được cộng số tiền chưa thuế với số tiền đã gồm thuế hoặc cộng một khoản hỗ trợ đã nằm trong hợp đồng ERP lần nữa.

Một sổ dự toán dùng được nên có các cột: `Mã hạng mục`, `Nhóm chi phí`, `Giai đoạn`, `Đơn vị`, `Khối lượng`, `Đơn giá`, `Thành tiền`, `Chi tiền thực tế hay phân bổ nội bộ`, `Nguồn số liệu`, `Giả định`, `Chủ sở hữu`, `Kỳ chi`, `Trạng thái phê duyệt`. Từng dòng cần truy vết về kế hoạch đào tạo, lịch huy động nhân sự hoặc thỏa thuận dịch vụ tương ứng.

## 3. Dự toán chi phí đào tạo

### 3.1. Lập ma trận đào tạo theo vai trò

Đơn vị lập dự toán nên dựa vào **số người cần học × nội dung phải học × số giờ/đợt đào tạo**, không chỉ dựa vào số lượng tài khoản ERP.

| Nhóm người học | Nội dung ưu tiên | Cách xác nhận hoàn thành |
|---|---|---|
| Chủ quy trình và quản lý | Thay đổi quy trình, điểm phê duyệt, KPI, phân nhiệm, xử lý ngoại lệ. | Duyệt quy trình và xác nhận tình huống phê duyệt đạt yêu cầu. |
| Người dùng chủ chốt (*key user/super user*) | Chức năng chuyên sâu, UAT, dữ liệu, lỗi phổ biến, kịch bản hỗ trợ tuyến đầu. | Thực hiện kịch bản đầu cuối và giải thích được lỗi, cách chuyển xử lý. |
| Nhân viên nghiệp vụ | Giao dịch theo chức danh, chứng từ, kiểm tra dữ liệu, báo cáo và quyền truy cập. | Thực hành các tác vụ bắt buộc trong môi trường đào tạo. |
| Nhân sự vận hành CNTT | Tài khoản, quyền, lịch chạy tích hợp, giám sát, sao lưu và quy trình xử lý sự cố. | Diễn tập ca sự cố và chuyển tuyến phù hợp. |
| Người dùng thời vụ và nhân sự mới | Bộ thao tác tối thiểu đúng vai trò, tài liệu tự học và quy trình xin hỗ trợ. | Kiểm tra năng lực hoặc chứng nhận nội bộ trước khi cấp quyền sản xuất. |

Để tính đúng số lượt, cần làm rõ một người có nhiều vai trò không, mỗi buổi có bao nhiêu học viên, số lớp cần tổ chức theo chi nhánh/ca làm việc và có cần lớp bù cho người vắng hay không. Ví dụ, 80 người học 8 giờ/người tương đương **640 giờ học viên**, nhưng số **giờ giảng viên** còn phụ thuộc cách chia lớp: tám lớp × tám giờ = 64 giờ giảng; không được nhầm 640 giờ học viên thành 640 giờ giảng.

### 3.2. Các khoản mục đào tạo

| Hạng mục | Cách ước lượng | Lưu ý |
|---|---|---|
| Phân tích nhu cầu và xây dựng tài liệu | Giờ thiết kế × đơn giá; số quy trình/kịch bản cần hướng dẫn. | Phân biệt tài liệu chuẩn của nhà cung cấp với hướng dẫn được chỉnh theo quy trình doanh nghiệp. |
| Giảng viên và chuyên gia nghiệp vụ | Giờ dạy × đơn giá theo hợp đồng; số buổi thực hành và buổi học bù. | Xác định phần nào đã bao gồm trong gói tư vấn. |
| Môi trường đào tạo | Thiết lập dữ liệu mẫu, tài khoản, cấu hình, thiết bị, truy cập và an toàn thông tin. | Không sử dụng dữ liệu cá nhân hoặc dữ liệu sản xuất nhạy cảm một cách không kiểm soát. |
| Phòng học, thiết bị, đi lại | Số ngày lớp, địa điểm, thiết bị, chi phí đi lại/lưu trú nếu phát sinh. | Tính riêng chi nhánh ở xa, các ca tối và lịch tăng cường. |
| Nền tảng học liệu | Phí nền tảng nếu cần, video, tài liệu, bài kiểm tra, tài liệu in. | Tránh mua công cụ trùng với nền tảng sẵn có. |
| Thời gian của học viên | Số người × giờ học × chi phí lao động theo giả định. | Thường là **chi phí nguồn lực nội bộ**; không mặc nhiên là khoản chi tiền tăng thêm. |
| Đào tạo bổ sung | Số lớp học lại do thay đổi quy trình hoặc kết quả đánh giá chưa đạt. | Dự toán theo rủi ro; không gắn một tỷ lệ cố định cho mọi tổ chức. |

**Công thức cơ bản:**

```text
Chi phí đào tạo chi tiền = Σ(giờ thiết kế × đơn giá dịch vụ)
                       + Σ(giờ giảng × đơn giá dịch vụ)
                       + môi trường + phòng học + tài liệu
                       + đi lại + chi phí học lại dự kiến

Giờ học viên = Σ(số người của từng vai trò × số giờ cần học của vai trò đó)

Giá trị thời gian học viên nội bộ = Σ(giờ học viên × đơn giá công lao động nội bộ)
```

Nếu chi phí lương của học viên đã nằm trong ngân sách lương thường xuyên, giờ học của họ có thể được theo dõi như một khoản **phân bổ nguồn lực hoặc chi phí cơ hội** để đánh giá năng lực sản xuất bị chiếm dụng. Chỉ đưa khoản này vào dòng ngân sách chi tiền nếu chính sách tài chính của doanh nghiệp quy định rõ. Không cộng thêm lần nữa nếu đã trả tiền tăng ca hoặc thuê người thay thế để xử lý đúng công việc bị gián đoạn đó.

### 3.3. Kiểm soát chất lượng đào tạo

Không nên nghiệm thu chỉ dựa vào danh sách điểm danh. Cần xác nhận người dùng thực hiện đúng thao tác và kiểm soát quan trọng: tạo đơn, nhận hàng, kiểm tra tồn theo lô, ghi nhận công nợ, phê duyệt chứng từ, xử lý lỗi tích hợp, in báo cáo và đối chiếu số liệu. Có thể đặt ngưỡng hoàn thành trước go-live cho từng chức danh và mở lớp bổ sung cho nhóm chưa đạt. Ngưỡng phải được chủ quy trình phê duyệt theo mức độ rủi ro, tránh áp một con số chung.

Khi nội dung đổi sau UAT hoặc diễn tập chuyển đổi, kế hoạch phải tính thêm công cập nhật hướng dẫn, thông báo thay đổi và tái đào tạo người bị ảnh hưởng. **Tài liệu được ký duyệt nhưng không phản ánh quy trình ERP cuối cùng vẫn là rủi ro triển khai.**

## 4. Chi phí thay thế nhân sự được điều động tham gia dự án

Trong ngữ cảnh ngân sách dự án, “thay thế nhân sự” là **bù đắp năng lực thực hiện công việc thường nhật** khi nhân sự nội bộ được dành thời gian cho ERP (*backfill*). Điều này không đồng nghĩa với chấm dứt hợp đồng lao động hoặc thay vị trí dài hạn.

### 4.1. Vì sao phải lập kế hoạch backfill?

Một trưởng kho, kế toán tổng hợp hay nhân viên mua hàng giỏi quy trình thường phải tham gia nhiều việc cùng lúc: thẩm định giải pháp, mô tả các trường hợp ngoại lệ, kiểm tra ánh xạ dữ liệu, UAT, kiểm kê, đối chiếu số dư và hướng dẫn đồng nghiệp. Nếu vẫn giữ nguyên 100% khối lượng nghiệp vụ thường ngày, họ không có đủ thời gian hoàn thành cả hai nhiệm vụ. Áp lực kéo dài có thể tạo lỗi giao dịch và làm chậm nghiệm thu.

Kế hoạch backfill nên xét theo **từng người, từng giai đoạn và phần trăm thời gian thực sự rời công việc thường ngày**:

| Vai trò | Khối lượng dự án điển hình | Nguồn lực thay thế cần xem xét |
|---|---|---|
| Kế toán trưởng/key user tài chính | Duyệt tài khoản, số dư mở, kiểm thử khóa sổ, đối chiếu báo cáo. | Nhân viên kế toán đủ thẩm quyền và năng lực cho các giao dịch thường ngày; vẫn giữ quyền phê duyệt phù hợp. |
| Trưởng kho/key user kho | Kiểm kê, mã hàng/lô/vị trí, UAT luồng nhập–xuất, kiểm tra chênh lệch tồn. | Người hỗ trợ tổ chức ca, nhập/xuất, kiểm kê; bố trí năng lực thực tế theo ca và địa điểm. |
| Nhân sự bán hàng/mua hàng | Kiểm tra giá, hợp đồng, đơn mua/đơn bán, ngoại lệ giao dịch. | Điều phối nhân viên thay thế, thuê nhân sự thời vụ hoặc điều chỉnh lịch xử lý. |
| Nhóm quản trị dữ liệu | Làm sạch, ghép trùng, chuyển dữ liệu và ký xác nhận. | Giảm tải tác vụ vận hành, bổ sung nhóm nhập/soát dữ liệu có kiểm soát. |

**Không phải vai trò nào cũng thay thế trực tiếp được.** Người có quyền phê duyệt bắt buộc hoặc hiểu biết đặc thù cần được bố trí người được ủy quyền hợp lệ; không giao quyền phê duyệt cho nhân sự thuê thời vụ chỉ để giảm chi phí. Việc phân nhiệm, giới hạn quyền truy cập và phê duyệt giao dịch phải được kiểm soát trong cả ERP lẫn hệ thống cũ.

### 4.2. Cách tính nhu cầu và chi phí

Quy đổi về FTE giúp so sánh năng lực cần thay thế:

```text
FTE cần bù trong một tháng = Σ(% thời gian nhân sự bị điều động khỏi nghiệp vụ)

Khối lượng bù (FTE-month) = FTE cần bù × số tháng áp dụng

Chi phí backfill trực tiếp = Σ(FTE-month × đơn giá thay thế/FTE-month)
                         + tuyển dụng/điều phối
                         + hướng dẫn, bàn giao
                         + tăng ca hoặc phụ phí ca (nếu có)
```

Ví dụ, hai kế toán dành 50% thời gian trong bốn tháng cho dự án ERP làm phát sinh **2 × 50% × 4 = 4 FTE-month** cần bù. Nếu thuê nguồn lực tương đương với đơn giá trọn gói 24 triệu VND/FTE-month thì chi phí thuê dự kiến là **96 triệu VND**. Đây là phép quy đổi khối lượng: doanh nghiệp vẫn phải xác minh khả năng tuyển một người toàn thời gian hay sắp xếp các ca phù hợp với nhiệm vụ cụ thể.

Các lựa chọn đáp ứng nhu cầu gồm điều chuyển nội bộ tạm thời, bổ sung nhân sự có thời hạn, thuê ngoài một phần tác vụ, tái phân bổ ca và làm thêm giờ theo chính sách hiện hành. So sánh các lựa chọn theo năng lực nghiệp vụ, thời gian hướng dẫn, quyền hạn, thời điểm bắt đầu, tính ổn định và tổng chi phí; phương án có đơn giá thấp nhất chưa chắc bảo đảm vận hành.

**Nguyên tắc tránh tính trùng:**

- Lương người được điều động sang dự án có thể được phân bổ vào chi phí dự án nếu chính sách kế toán quản trị cho phép; đó không tự động là khoản chi tăng thêm ngoài bảng lương.
- Khoản trả cho nhân sự thời vụ/thay thế là tiền chi thêm, nếu chưa nằm trong ngân sách nhân sự hiện hành.
- Nếu đã thuê người thay thế để bảo đảm năng suất trong cùng khoảng thời gian, không cộng tiếp toàn bộ “giá trị mất năng suất” của nhân sự được điều động vào **cùng một tổng chi phí kinh tế** khi hai khoản phản ánh cùng một tác động.
- Nếu một người tham gia cả UAT và đào tạo, phải dùng bảng phân bổ thời gian nhất quán; không ghi cùng một giờ thành hai giờ dự án.

### 4.3. Quản trị kế hoạch nhân sự dự phòng

Mỗi vị trí cần có: tên nhân sự tham gia ERP, vai trò trong dự án, mức huy động theo tuần/tháng, nhiệm vụ thường ngày được bàn giao, người thay thế, thời gian chuẩn bị, mức quyền được cấp, đơn giá, giai đoạn cần hỗ trợ và tiêu chí kết thúc. Chủ đơn vị nghiệp vụ chịu trách nhiệm phê duyệt khả năng bố trí; quản lý dự án kiểm tra xung đột lịch; nhân sự và tài chính xác nhận nguồn tuyển, chi phí và thỏa thuận phù hợp.

Các mốc dễ tăng đột biến nhu cầu là khóa số dư, chạy thử chuyển đổi, UAT đầu cuối, kiểm kê thực tế và tuần đầu go-live. Không nên phân bổ 30% thời gian cố định cho mọi tháng nếu thực tế có một tuần cần 100% năng lực của key user.

## 5. Dự toán hỗ trợ sau go-live

### 5.1. Phân biệt hypercare, bảo hành và hỗ trợ thường xuyên

| Loại hoạt động | Phạm vi điển hình | Cách dự toán |
|---|---|---|
| **Hypercare** | Bố trí chuyên gia trực tăng cường ngay sau go-live; xử lý lỗi phát sinh, hỗ trợ người dùng, kiểm tra dữ liệu, giám sát giao diện và rà soát giao dịch. | Số người theo vai trò × mức huy động × thời gian, phụ phí ngoài giờ/trực ca, công cụ theo dõi. |
| **Bảo hành nhà cung cấp** | Khắc phục lỗi sản phẩm hoặc hạng mục triển khai theo điều khoản được ký. | Xem chi phí đã bao gồm trong hợp đồng hay chưa; tách phạm vi bảo hành khỏi thay đổi yêu cầu. |
| **Hỗ trợ BAU** | Quản trị người dùng/quyền, giải đáp nghiệp vụ, xử lý sự cố định kỳ, giám sát vận hành, cập nhật và bảo trì. | Nhân sự nội bộ, hợp đồng hỗ trợ theo kỳ, hạ tầng/công cụ nếu phát sinh. |
| **Yêu cầu thay đổi sau triển khai** | Thay quy trình, thêm báo cáo, sửa tích hợp, mở rộng cơ sở hoặc tính năng mới. | Quản lý qua phạm vi thay đổi/đề xuất riêng; không tự động coi là lỗi được bảo hành. |

Một lỗi giao diện sau go-live có thể xuất phát từ nhiều nguyên nhân: dữ liệu nguồn không hợp lệ, ánh xạ thiếu, thay đổi API, cấu hình ERP, lỗi hạ tầng hoặc thao tác người dùng. Ngân sách hỗ trợ phải bao quát **xác định nguyên nhân và phối hợp giữa bên liên quan**, chứ không chỉ mua gói hỗ trợ phần mềm của nhà cung cấp ERP.

### 5.2. Thiết kế mô hình hỗ trợ theo cấp

Mô hình tham khảo cho ERP liên phòng ban:

```mermaid
flowchart TD
    U[Người dùng phát hiện vấn đề] --> L0[L0: Hướng dẫn thao tác và tài liệu tự phục vụ]
    L0 -->|Chưa giải quyết| L1[L1: Key user hoặc bộ phận hỗ trợ nghiệp vụ]
    L1 -->|Lỗi cấu hình, dữ liệu, phân quyền, tích hợp| L2[L2: CNTT nội bộ / ứng dụng ERP / tích hợp / dữ liệu]
    L2 -->|Lỗi sản phẩm hoặc chuyên môn nhà cung cấp| L3[L3: Nhà cung cấp ERP hoặc đơn vị tích hợp]
    L1 --> R[Phản hồi và xác nhận nghiệp vụ với người dùng]
    L2 --> R
    L3 --> L2
    R --> K[Đóng yêu cầu, cập nhật hướng dẫn và cơ sở tri thức]
```

Cần lập **RACI hoặc bảng trách nhiệm** cho tiếp nhận, phân loại, khôi phục dịch vụ, sửa lỗi lâu dài, phê duyệt dữ liệu điều chỉnh và thông báo người dùng. Với lỗi liên phòng ban, chỉ định một người điều phối yêu cầu đến khi khép lại; không để các bên chuyển phiếu qua lại vô thời hạn.

Ví dụ phân loại mức nghiêm trọng để nhóm dự án tự điều chỉnh:

| Mức | Ví dụ tác động | Hướng xử lý |
|---|---|---|
| P1 – nghiêm trọng | Không thể xuất kho ở nhiều địa điểm, không ghi nhận được đơn hàng trọng yếu hoặc sổ cái bị ảnh hưởng trên diện rộng. | Kích hoạt đầu mối trực, kênh leo thang, phương án duy trì nghiệp vụ và đối soát bổ sung. |
| P2 – cao | Một nhóm người dùng không hoàn tất tác vụ quan trọng, có phương án tạm thời được kiểm soát. | Ưu tiên xử lý và theo dõi trong ngày theo cam kết đã thống nhất. |
| P3 – thông thường | Vướng mắc thao tác hoặc báo cáo không ảnh hưởng tức thời đến giao dịch trọng yếu. | Xếp hàng hỗ trợ theo lịch, cập nhật hướng dẫn và theo dõi thời gian xử lý. |

**Thời gian phản hồi** là thời điểm có người xác nhận đã tiếp nhận; **thời gian khôi phục hoặc xử lý** là mốc khác. Hai chỉ tiêu phải được định nghĩa rõ trong SLA/OLA cùng khung giờ phục vụ (ví dụ giờ hành chính hay ca cuối tuần), cách tính thời gian tạm dừng, người nhận thông báo và thời điểm chuyển cấp. Không tự áp cam kết 24/7 nếu hợp đồng và nhân sự chỉ đáp ứng giờ hành chính.

### 5.3. Khoản mục chi phí hỗ trợ

- Nhân sự trực hypercare: tư vấn ERP, kế toán, kho, bán hàng, tích hợp, dữ liệu, bảo mật và quản trị quyền theo rủi ro thực tế.
- Ca ngoài giờ/cuối tuần và các đợt cao điểm như khóa sổ, chốt đơn, nhận hàng hoặc kiểm kê.
- Nhân sự L1/L2 nội bộ, đào tạo tiếp nhận từ nhà cung cấp, tài liệu lỗi thường gặp và quy trình leo thang.
- Hợp đồng bảo trì/hỗ trợ sau thời gian cam kết ban đầu; xác định mức dịch vụ và phạm vi được bao gồm.
- Công cụ tạo và quản lý ticket, giám sát API/queue, cảnh báo giao dịch lỗi, đối soát dữ liệu nếu phát sinh chi phí tăng thêm.
- Hoạt động chuyển giao sang BAU, tập huấn nhân viên mới, rà soát định kỳ quyền truy cập và lịch sử sửa dữ liệu.

Phải kiểm tra các khoản đã nằm trong giấy phép, phí hosting, hợp đồng tích hợp hoặc phí dịch vụ ERP để tránh cộng trùng. Chi phí hỗ trợ cho giao diện kết nối CRM, website, ngân hàng hoặc dịch vụ hóa đơn có thể thuộc nhà cung cấp riêng; cần làm rõ bên nào chịu trách nhiệm sửa từng phần.

### 5.4. Điều kiện kết thúc hypercare

Không nên kết thúc hypercare chỉ vì đã hết hai hoặc bốn tuần theo lịch. Đề xuất các điều kiện cần xét: số và mức độ sự cố còn mở trong ngưỡng được duyệt; tỷ lệ giao dịch nghiệp vụ chính hoàn thành ổn định; tích hợp hoạt động và đối soát được; sự cố lặp có giải pháp; quy trình L1–L3 cùng danh sách liên hệ đã bàn giao; hướng dẫn, quyền quản trị và dữ liệu giám sát được đội BAU tiếp nhận; chủ nghiệp vụ và vận hành ký xác nhận.

Nếu chưa đạt điều kiện, nhóm dự án phải dự toán thêm thời gian hypercare, xác định người phê duyệt và nguồn kinh phí. Mở rộng hỗ trợ là **quyết định chi phí và năng lực**, không nên ngầm kéo dài miễn phí khi hợp đồng không cam kết.

## 6. Ví dụ tính ngân sách bằng VND cho dự án ERP

Giả sử doanh nghiệp phân phối triển khai ERP cho tài chính, bán hàng, mua hàng và kho. Dự án cần một đợt đào tạo người dùng cuối, huy động key user trong bốn tháng, hypercare hai tháng sau go-live và hợp đồng hỗ trợ cho mười tháng tiếp theo. **Toàn bộ số tiền sau đây là giả định minh họa, không phải báo giá thị trường, chưa xét thuế và chưa bao gồm các hạng mục ERP khác** như giấy phép, tùy biến hay di chuyển dữ liệu.

### 6.1. Chi phí đào tạo chi tiền

| Hạng mục | Khối lượng và đơn giá giả định | Thành tiền (triệu VND) |
|---|---|---:|
| Thuê chuyên gia xây tài liệu theo quy trình | 100 giờ × 0,45 triệu/giờ | 45,0 |
| Thuê giảng viên và tổ chức thực hành | 60 giờ × 0,60 triệu/giờ | 36,0 |
| Phòng học, thiết bị và hậu cần | Gói cho các đợt đào tạo | 12,0 |
| Chuẩn bị học liệu số/công cụ bổ sung | Gói theo nhu cầu | 9,0 |
| **Cộng đào tạo chi tiền** | | **102,0** |

Giả sử 80 nhân viên, mỗi người cần tám giờ học, tổng cộng **640 giờ học viên**. Nếu đơn giá lao động nội bộ dùng để phân tích là 180.000 VND/giờ, giá trị thời gian học viên là **115,2 triệu VND** (640 × 0,18 triệu). Ghi riêng chỉ tiêu sử dụng nguồn lực này; **chưa cộng vào ngân sách chi tiền 102 triệu**. Để tính giá trị kinh tế toàn diện, phải xác minh có trùng với chi phí thuê người thay thế hoặc với phần công đã phân bổ trong dự toán khác hay không.

### 6.2. Chi phí backfill chi tiền

| Hạng mục | Khối lượng và đơn giá giả định | Thành tiền (triệu VND) |
|---|---|---:|
| Bù công việc cho hai key user tài chính | 2 người × 50% FTE × 4 tháng × 24 triệu/FTE-month | 96,0 |
| Bù công việc cho ba key user kho | 3 người × 25% FTE × 4 tháng × 18 triệu/FTE-month | 54,0 |
| Tuyển, hướng dẫn và bàn giao việc thay thế | Gói dự kiến | 8,0 |
| **Cộng backfill chi tiền** | | **158,0** |

Hai dòng đầu lần lượt tương đương **4 FTE-month** của tài chính và **3 FTE-month** của kho. Cần kiểm tra kế hoạch ca và nhu cầu thực tế trước khi ký thuê; quy đổi 0,75 FTE/tháng của kho không tự động bảo đảm có thể tuyển một nhân sự làm 75% thời gian.

### 6.3. Chi phí hỗ trợ sau go-live chi tiền

| Hạng mục | Khối lượng và đơn giá giả định | Thành tiền (triệu VND) |
|---|---|---:|
| Chuyên gia ERP/tích hợp trực hypercare | 2 người × 50% FTE × 2 tháng × 50 triệu/FTE-month | 100,0 |
| Hỗ trợ tăng cường ngoài giờ, tiếp nhận yêu cầu | 2 tháng × 12 triệu/tháng | 24,0 |
| Hợp đồng hỗ trợ sau hypercare | 10 tháng × 15 triệu/tháng | 150,0 |
| Bàn giao kiến thức và thiết lập theo dõi vận hành | Một gói công việc | 18,0 |
| **Cộng hỗ trợ chi tiền** | | **292,0** |

Giả sử thêm hai nhân viên nội bộ hỗ trợ 25% FTE trong hai tháng với đơn giá phân bổ 25 triệu/FTE-month: giá trị nguồn lực là **2 × 25% × 2 × 25 = 25 triệu VND**, ghi riêng nếu lương đã thuộc ngân sách hiện hành. Cần xác nhận các chuyên gia trực hypercare và dịch vụ hỗ trợ tăng cường không trùng phạm vi thanh toán của hợp đồng triển khai.

### 6.4. Tổng hợp, dự phòng và phạm vi số liệu

| Thành phần ngân sách chi tiền | Triệu VND |
|---|---:|
| Đào tạo | 102,0 |
| Backfill | 158,0 |
| Hypercare và hỗ trợ sau triển khai | 292,0 |
| **Tổng chi tiền cơ sở** | **552,0** |
| Dự phòng rủi ro giả định 10% × 552,0 | 55,2 |
| **Ngân sách đề xuất cho ba nhóm chi phí** | **607,2** |

Trong ví dụ, tỷ lệ **10% chỉ là giả định minh họa** để tính nhanh. Dự án thực tế nên dự phòng dựa trên danh sách rủi ro có đánh giá xác suất, tác động và khả năng sử dụng quỹ; có thể dùng các khoảng dự toán theo kịch bản. **607,2 triệu VND không phải tổng ngân sách ERP**, và không bao gồm giá trị thời gian người dùng nội bộ đã nêu, trừ khi được xét và phê duyệt theo một cơ sở tính nhất quán. Nếu doanh nghiệp cần tổng chi phí kinh tế, phải hòa giải các khoản phân bổ nguồn lực với tiền backfill và ngân sách lương để không cộng trùng.

### 6.5. Phân tích độ nhạy để chuẩn bị quyết định

| Biến động giả định | Tác động trực tiếp trước dự phòng |
|---|---:|
| Hypercare kéo dài thêm một tháng với cùng mức huy động chuyên gia và hỗ trợ tăng cường | 50 + 12 = **62 triệu VND** |
| Thêm 20 giờ giảng viên thuê ngoài | 20 × 0,60 = **12 triệu VND** |
| Key user tài chính phải dành 75% thay vì 50% FTE trong bốn tháng, nếu thuê bù đúng tỷ lệ | 2 × (75% − 50%) × 4 × 24 = **48 triệu VND** |
| Hợp đồng hỗ trợ sau hypercare tăng từ 15 lên 18 triệu/tháng cho 10 tháng | 10 × (18 − 15) = **30 triệu VND** |

Các biến động trên là **tình huống độc lập**. Không tự cộng chúng thành một dự báo nếu chưa có kịch bản tổng hợp được duyệt. Ví dụ, kéo dài hypercare một tháng có thể làm thời hạn hợp đồng BAU bắt đầu muộn hơn; cần kiểm tra lại kỳ dịch vụ để không thanh toán hai lần cho cùng phạm vi hỗ trợ.

## 7. Biến dự toán thành kế hoạch nguồn lực và dòng tiền

Dự toán đủ tốt phải trả lời ba câu hỏi khác nhau: **cần bao nhiêu người/giờ**, **sẽ phải chi bao nhiêu tiền** và **chi vào kỳ nào**.

### 7.1. Phân biệt các cách nhìn ngân sách

- **Ngân sách chi tiền (*cash/incremental budget*):** chi trả thực tế tăng thêm theo hợp đồng, thuê nhân sự, phụ cấp được duyệt, công cụ hoặc dịch vụ hỗ trợ.
- **Phân bổ công nội bộ:** số giờ hoặc FTE đội nội bộ dành cho dự án, được ghi nhận phục vụ quản lý tải công việc và báo cáo chi phí quản trị; cách hạch toán phụ thuộc chính sách doanh nghiệp.
- **Chi phí cơ hội:** giá trị của công việc bị trì hoãn hoặc năng suất khác có thể mất khi huy động nguồn lực; dùng để cân nhắc quyết định, không mặc nhiên biến thành một khoản thanh toán.
- **Tổng chi phí sở hữu (*TCO*):** đánh giá nhiều kỳ của vận hành, hỗ trợ, giấy phép, nhân sự và thay đổi; phải chỉ rõ thời gian phân tích và tránh chồng lấn với ngân sách dự án.

Việc phân loại thành chi phí vốn hay chi phí hoạt động, có được ghi nhận là tài sản hay không, phụ thuộc chuẩn mực và chính sách kế toán áp dụng; nhóm dự án không nên tự kết luận chỉ từ tên khoản mục. Tài chính/kế toán cần thống nhất mã hạch toán và cơ sở ghi nhận trước khi trình ngân sách.

### 7.2. Lập lịch theo thời điểm phát sinh

Ví dụ lịch theo giai đoạn (không nhằm phân bổ lại số tiền minh họa ở mục 6):

| Mốc | Cam kết tài chính cần chốt | Bằng chứng quản trị |
|---|---|---|
| Trước UAT | Chuyên gia viết tài liệu, lịch lớp, thiết bị, backfill cho key user. | Hợp đồng/phê duyệt, ma trận đào tạo, bảng huy động nguồn lực. |
| Trước cutover | Lớp học bù, ca hỗ trợ kiểm kê/khóa số, phương án trực go-live. | Kế hoạch chuyển đổi, danh sách trực, kiểm tra năng lực người dùng. |
| Tháng go-live đến kết thúc hypercare | Công tư vấn trực, tiếp nhận ticket, công cụ giám sát và xử lý lỗi. | Nhật ký sự cố, báo cáo SLA/OLA, số liệu đối soát và biên bản kết thúc hypercare. |
| Sau hypercare | Hợp đồng BAU, chuyển giao kiến thức và đào tạo người dùng mới. | Biên bản bàn giao, chủ vận hành, hợp đồng dịch vụ và báo cáo vận hành định kỳ. |

Một khoản dự toán cần theo dõi cả **ngân sách được duyệt**, **giá trị đã cam kết trên hợp đồng/đơn đặt hàng**, **chi phí đã phát sinh**, **số tiền đã thanh toán** và **ước tính còn phải chi**. Chúng không đồng nghĩa: thanh toán ít trong tháng chưa chắc tiết kiệm nếu công việc đã hoàn thành nhưng hóa đơn chưa đến.

## 8. Quản lý thay đổi, dự phòng và trách nhiệm phê duyệt

### 8.1. Khóa đường cơ sở ngân sách

Khi đã duyệt, cần lưu đường cơ sở (*baseline*) của khối lượng, đơn giá, mốc chi và giả định. Khi số lượng người dùng tăng, phạm vi ERP mở rộng, UAT phải chạy lại hoặc hypercare kéo dài, phải lập **yêu cầu thay đổi** ghi rõ nguyên nhân, số tiền/nguồn lực bổ sung, rủi ro nếu không chi, lựa chọn thay thế và người phê duyệt.

Một bảng theo dõi thay đổi tối thiểu:

| Trường | Ví dụ minh họa |
|---|---|
| Change ID | CR-TRAIN-02 |
| Kích hoạt | Thêm chi nhánh triển khai trong đợt go-live |
| Ảnh hưởng | Cần lớp đào tạo bổ sung, một key user trực thêm ba ngày |
| Phương án | Đào tạo trực tuyến kết hợp một buổi thực hành tại kho |
| Dự toán chênh lệch | Tách giờ giảng, di chuyển, giờ key user và backfill nếu phát sinh |
| Phê duyệt | Quản lý dự án đề xuất; chủ nghiệp vụ, tài chính và cấp có thẩm quyền xác nhận |

**Dự phòng rủi ro** phục vụ các rủi ro nhận diện trong phạm vi đã duyệt; **dự trữ quản lý**, nếu được sử dụng, do cấp có thẩm quyền quản lý cho các tình huống vượt đường cơ sở hoặc chưa xác định rõ. Hai quỹ không nên nhập làm một cách tùy tiện. Mọi lần sử dụng phải có bằng chứng, số dư và người phê duyệt.

### 8.2. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm đối với ba nhóm chi phí |
|---|---|
| Nhà tài trợ và ban chỉ đạo | Chốt mức đầu tư, ưu tiên năng lực triển khai, phê duyệt thay đổi vượt thẩm quyền dự án. |
| Quản lý dự án ERP | Gom dự toán, lịch huy động, baseline, rủi ro, cam kết và dự báo chi phí hoàn thành. |
| Chủ quy trình nghiệp vụ | Xác nhận nhu cầu học, mức huy động key user, công việc cần backfill và điều kiện nghiệm thu. |
| HR/đơn vị quản lý nhân sự | Sắp xếp điều chuyển hoặc tuyển tạm thời, kiểm soát điều kiện hợp đồng, bàn giao và năng lực thay thế. |
| Tài chính/kế toán | Xác định đơn giá, thuế, cơ sở hạch toán, kiểm tra chi trùng và theo dõi kỳ chi. |
| Trưởng nhóm đào tạo/đổi mới | Chịu trách nhiệm kế hoạch lớp, tài liệu, kiểm tra đầu ra và học lại. |
| Trưởng nhóm hỗ trợ ERP/CNTT | Thiết kế trực hypercare, xử lý ticket, bàn giao BAU, SLA/OLA và giám sát tích hợp. |
| Nhà cung cấp ERP/đối tác tích hợp | Cam kết khối lượng, đơn giá, trách nhiệm hỗ trợ, phạm vi bảo hành và hoạt động chuyển giao theo hợp đồng. |

Đơn vị nghiệp vụ phải xác nhận người tham gia ERP thực sự có thời gian được phân bổ. Một bản lịch “0,5 FTE cho dự án” không có kế hoạch bàn giao công việc thường nhật sẽ không bảo đảm có 0,5 FTE khả dụng.

## 9. Các rủi ro thường gặp và cách kiểm soát

| Rủi ro | Dấu hiệu sớm | Biện pháp |
|---|---|---|
| Dự toán đào tạo chỉ tính tiền giảng viên | Thiếu lớp theo ca/kho, không có thiết bị thực hành, người dùng vắng nhiều. | Ma trận theo vai trò, số lớp, lịch ca, học bù và dự toán giờ học viên. |
| Lẫn giờ học viên với giờ giảng viên | Số giờ thuê tư vấn tăng bất thường khi thêm học viên. | Tách giờ học viên, giờ giảng và số lớp; kiểm tra công thức. |
| Key user vẫn gánh nguyên việc cũ | UAT trễ, tài liệu không được duyệt, các đợt đối soát kéo dài. | Lập lịch huy động theo tuần, ký kế hoạch bàn giao, bố trí backfill. |
| Nhân sự thay thế không có quyền hoặc năng lực | Nghiệp vụ tắc ở bước phê duyệt, phát sinh phân quyền vượt mức. | Phê duyệt ủy quyền hợp lệ, đào tạo người thay, kiểm thử phân nhiệm. |
| Phí hypercare bị tính hai lần | Gói triển khai và hợp đồng hỗ trợ đều có nhân sự/trực cùng thời gian. | Lập ma trận phạm vi hợp đồng, vai trò, khung giờ và đầu việc được bao gồm. |
| Thiếu kinh phí khi hypercare kéo dài | Nhiều lỗi P1/P2 còn mở, không đạt tiêu chí bàn giao BAU. | Đặt điều kiện thoát, kịch bản kéo dài và cơ chế duyệt trước khi hết gói. |
| Không có chủ sở hữu lỗi liên hệ thống | CRM, ERP và đơn vị tích hợp chuyển yêu cầu qua lại. | Chỉ định chủ ticket, đường leo thang và tiêu chí khép lỗi dựa trên nghiệp vụ. |
| Tiết kiệm giả do chỉ nhìn số tiền đã thanh toán | Hóa đơn đến muộn, công đã làm nhưng chưa ghi nhận. | Theo dõi ngân sách, cam kết, phát sinh thực tế và ước tính hoàn thành. |

## 10. Bài tập áp dụng

Một doanh nghiệp triển khai ERP chuẩn bị ngân sách cho ba nhóm chi phí. Các dữ kiện được giả định như sau:

- Đào tạo: 60 người, mỗi người học 10 giờ. Thuê giảng viên 40 giờ với đơn giá 0,7 triệu VND/giờ. Xây dựng tài liệu 50 giờ với đơn giá 0,4 triệu VND/giờ. Chi phí lớp học và công cụ là 10 triệu VND. Đơn giá để phân tích thời gian học viên nội bộ là 0,15 triệu VND/giờ.
- Backfill: hai key user dành 50% thời gian cho ERP trong ba tháng. Chi phí thuê nguồn lực thay thế là 22 triệu VND/FTE-month; chi phí bàn giao 4 triệu VND.
- Hỗ trợ: một chuyên gia trực 100% trong một tháng với đơn giá 45 triệu VND/FTE-month. Phí hỗ trợ vận hành trong năm tháng tiếp theo là 12 triệu VND/tháng. Chưa tính chi phí khác.
- Doanh nghiệp giả định dự phòng rủi ro bằng 8% tổng **chi tiền cơ sở** của ba nhóm. Các con số là giả định trước thuế.

**Yêu cầu:**

1. Tính giờ học viên và chi phí đào tạo chi tiền, đồng thời tách giá trị thời gian học viên nội bộ.
2. Tính khối lượng FTE-month và chi phí backfill.
3. Tính chi phí hỗ trợ sau go-live và tổng ngân sách chi tiền gồm dự phòng.
4. Nếu hypercare kéo dài thêm nửa tháng với cùng chuyên gia và đơn giá, ngân sách trực tiếp tăng bao nhiêu? Cần kiểm tra điều kiện gì trước khi dùng quỹ dự phòng?

### Gợi ý tự đối chiếu

| Khoản mục | Cách tính | Kết quả |
|---|---|---:|
| Giờ học viên | 60 × 10 | 600 giờ |
| Đào tạo chi tiền | 40 × 0,7 + 50 × 0,4 + 10 | 58 triệu VND |
| Giá trị thời gian học viên nội bộ, ghi riêng | 600 × 0,15 | 90 triệu VND |
| Khối lượng backfill | 2 × 50% × 3 | 3 FTE-month |
| Backfill chi tiền | 3 × 22 + 4 | 70 triệu VND |
| Hỗ trợ sau go-live | 1 × 45 + 5 × 12 | 105 triệu VND |
| Tổng chi tiền cơ sở | 58 + 70 + 105 | 233 triệu VND |
| Dự phòng 8% | 233 × 8% | 18,64 triệu VND |
| **Ngân sách chi tiền dự kiến** | 233 + 18,64 | **251,64 triệu VND** |
| Thêm nửa tháng chuyên gia hypercare | 0,5 × 45 | **22,5 triệu VND** |

Khoản phát sinh 22,5 triệu VND lớn hơn quỹ dự phòng ban đầu 18,64 triệu VND nếu quỹ chưa sử dụng. Nhóm dự án phải xác định nguyên nhân kéo dài, phạm vi hỗ trợ còn thiếu, tác động đến hợp đồng BAU và xin phê duyệt phần nguồn lực/kinh phí cần thiết; không tự chi vượt ngân sách. Giá trị thời gian học viên nội bộ 90 triệu được báo cáo riêng và **không cộng cơ học vào 251,64 triệu**.

## 11. Checklist để chốt dự toán với các bên liên quan

- [ ] Đã xác định số người dùng, nhóm vai trò, số cơ sở/ca, số lớp, giờ giảng và giờ học viên chưa?
- [ ] Đã tách rõ phí giảng viên, làm tài liệu, thiết lập thực hành, hậu cần và đào tạo bổ sung chưa?
- [ ] Đã có kế hoạch dành thời gian cho key user theo giai đoạn, người thay thế, quyền được ủy quyền và thời gian bàn giao chưa?
- [ ] Đã xác định rõ tiền chi thêm so với lương/phân bổ công nội bộ và loại bỏ các khoản tính trùng chưa?
- [ ] Đã có mô hình hỗ trợ L1–L3, phạm vi hypercare, điều kiện kết thúc, SLA/OLA và bên chịu trách nhiệm lỗi tích hợp chưa?
- [ ] Đã đối chiếu phạm vi bảo hành và phí hỗ trợ với hợp đồng ERP, tích hợp và dịch vụ liên quan chưa?
- [ ] Đã lập lịch ngân sách, cam kết chi, dự phòng rủi ro, chủ sở hữu chi phí và cơ chế phê duyệt thay đổi chưa?
- [ ] Đã có tiêu chí đánh giá người học, chấp nhận năng lực vận hành và ký bàn giao hỗ trợ BAU chưa?

**Đầu ra tối thiểu của chủ đề “Ngân sách và nguồn lực”** là một bảng dự toán có công thức và giả định kiểm tra được, một kế hoạch huy động/backfill theo tuần hoặc tháng, một kế hoạch đào tạo theo vai trò và một phương án hỗ trợ sau triển khai có phạm vi hợp đồng, trách nhiệm, thời hạn và điều kiện bàn giao. Những đầu ra này giúp quyết định triển khai ERP khả thi cả về năng lực con người lẫn chi phí trong suốt quá trình kiểm thử, chuyển đổi và vận hành ổn định.
