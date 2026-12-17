# Kế hoạch nhân sự theo kỹ năng và giai đoạn khi triển khai ERP

## 1. Vì sao dự án ERP phải lập kế hoạch nhân sự theo kỹ năng và giai đoạn?

Triển khai **ERP_IMPLEMENTATION** là quá trình lập kế hoạch và đưa hệ thống ERP vào vận hành, từ lựa chọn giải pháp, khảo sát chênh lệch nghiệp vụ (*fit–gap*), thiết kế và cấu hình, cho tới tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Mỗi công đoạn cần những nhóm năng lực khác nhau. Một tổ chức có thể đủ tổng số người nhưng vẫn thiếu đúng người ở thời điểm quan trọng.

Ví dụ, trong giai đoạn khảo sát quy trình, dự án cần chủ quy trình và chuyên gia nghiệp vụ (SME) có thẩm quyền giải thích ngoại lệ kinh doanh. Khi kiểm thử tích hợp, dự án lại cần kỹ sư tích hợp, chuyên gia dữ liệu và người hiểu luồng nghiệp vụ đầu-cuối. Đến thời điểm *go-live*, các đầu mối vận hành, hỗ trợ người dùng và người có quyền quyết định sự cố quan trọng hơn việc tăng số lập trình viên cấu hình mới.

**Kế hoạch nhân sự theo kỹ năng và giai đoạn** là tài liệu xác định:

- **Việc gì** phải hoàn thành và cần đầu ra có thể nghiệm thu nào.
- **Năng lực gì** phải có để tạo và kiểm tra đầu ra đó.
- **Ai** đảm nhiệm, có quyền quyết định hay chỉ trực tiếp thực hiện.
- **Khi nào** năng lực được huy động, ở mức độ bao nhiêu và trong bao lâu.
- **Nguồn lực thay thế, chi phí và phương án ứng phó** nếu người chủ chốt không sẵn sàng.

Sau bài học, người học có thể xây dựng danh mục năng lực cần thiết cho một dự án ERP, phân bổ nhân sự theo từng giai đoạn, tính công suất khả dụng theo FTE, phát hiện nút thắt về kỹ năng và thiết kế phương án huy động hoặc chuyển giao để giảm rủi ro tiến độ.

## 2. Phân biệt số người, công suất, năng lực và thẩm quyền

Bốn khái niệm liên quan nhưng không thay thế cho nhau:

| Khái niệm | Ý nghĩa | Ví dụ trong dự án ERP |
| --- | --- | --- |
| **Headcount** | Số người được phân công, bất kể mức độ tham gia | Ba kế toán được ghi tên trong nhóm kiểm thử. |
| **FTE – Full-Time Equivalent** | Tỷ lệ thời gian tương đương làm việc toàn thời gian dành cho dự án | Ba người, mỗi người 0,2 FTE, tạo tổng 0,6 FTE trong cùng tuần. |
| **Năng lực/kỹ năng** | Khả năng thực hiện một công việc đến tiêu chuẩn yêu cầu | Chỉ một người biết đối soát giá vốn và bút toán tồn kho. |
| **Thẩm quyền** | Quyền phê duyệt, chấp nhận rủi ro hoặc quyết định quy trình | Chủ quy trình tài chính ký chấp nhận kết quả UAT; người thử nghiệm không tự phê duyệt thay. |

Tăng headcount không bảo đảm tăng năng lực xử lý. Hai người biết nhập chứng từ cơ bản chưa chắc thay thế được SME có kinh nghiệm khóa sổ, cấu hình định khoản và kiểm soát kế toán. Mặt khác, thuê tư vấn ERP giỏi cấu hình không có nghĩa tư vấn có quyền quyết định chính sách kế toán của doanh nghiệp.

Kế hoạch phải quản trị **hai trục đồng thời**:

1. **Trục thời gian:** năng lực nào cần vào tuần hoặc giai đoạn nào.
2. **Trục trách nhiệm:** ai thực hiện (*Responsible*), ai chịu trách nhiệm cuối cùng (*Accountable*), ai được tham vấn và ai cần biết thông tin.

Các cột “nhân sự”, “vai trò”, “% thời gian”, “ngày bắt đầu/kết thúc” chỉ có giá trị khi gắn với công việc cụ thể, kỹ năng đã xác minh và đầu ra dự kiến.

## 3. Các nhóm vai trò và kỹ năng cốt lõi

Một dự án ERP thường kết hợp **đội nội bộ** (sở hữu quy trình, dữ liệu và quyết định kinh doanh) với **đội triển khai bên ngoài** (tư vấn giải pháp, kỹ thuật, cấu hình hoặc hỗ trợ phương pháp). Cần lập sơ đồ trách nhiệm ngay khi khởi động để tránh tình trạng “mọi người cùng tham gia nhưng không ai quyết định”.

| Nhóm vai trò | Kỹ năng và trách nhiệm chính | Đầu ra cần thể hiện trên kế hoạch |
| --- | --- | --- |
| **Nhà bảo trợ/Ban chỉ đạo** | Quyết định ưu tiên, ngân sách, phạm vi, xử lý xung đột giữa phòng ban; phê duyệt *go/no-go* theo quy chế | Quyết định mốc, phê duyệt thay đổi và biên bản go/no-go |
| **Quản lý dự án/PMO** | Lập và điều phối kế hoạch, quản trị phụ thuộc, rủi ro, thay đổi, nguồn lực và báo cáo | Baseline tiến độ, bảng phân bổ nhân sự, nhật ký rủi ro và quyết định |
| **Chủ quy trình/SME chức năng** | Hiểu quy trình mua hàng, bán hàng, kho, tài chính, nhân sự; giải thích ngoại lệ và yêu cầu kiểm soát | Quy trình đích, fit–gap, quy tắc nghiệp vụ, xác nhận UAT |
| **Tư vấn ERP theo phân hệ** | Hiểu sản phẩm ERP, cấu hình, tham số, phân tích fit–gap và kiểm thử chức năng | Tài liệu cấu hình, kịch bản nghiệp vụ, hướng dẫn sử dụng |
| **Kiến trúc sư giải pháp/kỹ sư tích hợp** | Thiết kế luồng đầu-cuối, API, đồng bộ dữ liệu, xử lý lỗi và vận hành tích hợp | Thiết kế giao diện, đặc tả dữ liệu, kết quả SIT, giám sát tích hợp |
| **Chủ dữ liệu/nhóm di chuyển dữ liệu** | Chất lượng dữ liệu, ánh xạ, làm sạch, ETL, đối soát số dư, xử lý sai lệch | Mapping, bộ dữ liệu thử, báo cáo đối soát và biên bản chấp nhận |
| **Bảo mật và kiểm soát nội bộ** | Thiết kế vai trò, quyền truy cập, tách biệt nhiệm vụ, ghi vết và quản lý rủi ro | Ma trận phân quyền, kết quả kiểm tra SoD và kiểm thử quyền |
| **QA/Test lead và key user** | Chiến lược kiểm thử, quản lý lỗi, xây dựng và chạy kịch bản xuyên phòng ban | Test plan, chứng cứ SIT/UAT, nhật ký lỗi, biên bản nghiệm thu |
| **Quản trị thay đổi và đào tạo** | Phân tích tác động, truyền thông, đào tạo theo vai trò, đo mức độ tiếp nhận | Kế hoạch đào tạo, danh sách năng lực cần đạt, đánh giá sẵn sàng |
| **Hạ tầng, vận hành và hỗ trợ** | Môi trường, sao lưu/khôi phục, giám sát, xử lý sự cố, quy trình bàn giao | Checklist cutover, runbook, kế hoạch hypercare, SLA hỗ trợ |

Không phải dự án nào cũng cần một người riêng cho từng vai trò. Một người có thể kiêm nhiều nhiệm vụ nếu **không xung đột kiểm soát**, có đủ năng lực và công suất. Ví dụ, một trưởng nhóm dữ liệu có thể đồng thời thiết kế mapping và điều phối kiểm thử dữ liệu, nhưng người sở hữu số dư kế toán vẫn phải xác nhận kết quả đối soát theo thẩm quyền.

### 3.1. Những năng lực dễ bị bỏ quên

Các kế hoạch thường tập trung vào tư vấn phân hệ, lập trình viên và quản lý dự án nhưng chưa bố trí rõ:

- Người chịu trách nhiệm chất lượng **dữ liệu gốc**, mã hàng, mã khách hàng và quy tắc làm sạch.
- Chuyên gia **đối soát tài chính – kho – đơn hàng** sau mỗi vòng chuyển đổi dữ liệu.
- Người có khả năng xác nhận **phân quyền và tách biệt nhiệm vụ** giữa đề nghị, duyệt, nhận hàng và thanh toán.
- Đại diện nghiệp vụ để chạy **giao dịch liên phòng ban**, không chỉ kiểm thử từng màn hình.
- Người có quyền giải quyết **xung đột quy trình** khi nhiều bộ phận có cách làm khác nhau.
- Đội **hỗ trợ sau go-live**, có đủ quyền truy cập, nhật ký xử lý và kiến thức điều tra lỗi.
- Người chịu trách nhiệm **đào tạo lại nhân viên** do luân chuyển, nghỉ việc hoặc thay đổi cơ cấu.

Đây thường là các nút thắt vì dự án không thể “mua ngay” kiến thức ngầm về quy trình và dữ liệu nội bộ của doanh nghiệp.

## 4. Phân bổ nhân sự theo từng giai đoạn triển khai

Các giai đoạn có thể chồng lấn hoặc lặp lại tùy quy mô triển khai. Bảng sau mô tả **thời điểm trọng tâm** của từng nhóm kỹ năng, không phải quy định cứng rằng một vai trò chỉ xuất hiện ở một giai đoạn.

| Giai đoạn | Hoạt động và đầu ra chính | Kỹ năng/nhân sự cần ưu tiên |
| --- | --- | --- |
| **1. Khởi động và lựa chọn giải pháp** | Xác nhận mục tiêu, phạm vi, tiêu chí chọn giải pháp, dự toán sơ bộ và cơ chế ra quyết định | Nhà bảo trợ, PM, chủ quy trình, IT/kiến trúc, tài chính, mua sắm và pháp chế khi liên quan |
| **2. Khảo sát fit–gap, thiết kế đích** | Phân tích quy trình hiện tại, khoảng cách, ngoại lệ, quy trình đích, quyết định cấu hình/tùy biến | Chủ quy trình, SME từng phân hệ, tư vấn chức năng, kiến trúc sư, kiểm soát nội bộ, chủ dữ liệu |
| **3. Cấu hình, tích hợp, chuẩn bị dữ liệu** | Cấu hình phân hệ, thiết kế và xây dựng giao diện, ma trận quyền, làm sạch và ánh xạ dữ liệu | Tư vấn ERP, kỹ sư tích hợp, dữ liệu, bảo mật, hạ tầng; SME tham gia quyết định và xác nhận từng phần |
| **4. SIT và sửa lỗi** | Chạy luồng liên hệ thống, kiểm tra thông điệp, bút toán, luồng ngoại lệ, xử lý và kiểm thử lại lỗi | Test lead, QA, tích hợp, tư vấn phân hệ, dữ liệu, đại diện SME và quản trị môi trường |
| **5. UAT và chuẩn bị chuyển đổi** | Người dùng xác nhận kịch bản nghiệp vụ, luyện thao tác, xác minh số dư, diễn tập cutover | Key user và SME nghiệp vụ ở mức huy động cao; dữ liệu, QA, tư vấn, vận hành, đào tạo |
| **6. Go-live/cutover** | Chuyển dữ liệu cuối, đối soát, khóa/mở hệ thống, kiểm tra đầu-cuối, ra quyết định go/no-go | Ban chỉ đạo có thẩm quyền, cutover lead, dữ liệu, IT, chủ quy trình, hỗ trợ nghiệp vụ, nhà cung cấp hệ thống cũ khi cần |
| **7. Hypercare và bàn giao vận hành** | Giám sát, giải quyết sự cố, đào tạo bổ sung, bàn giao tài liệu và quyền quản trị | Vận hành ứng dụng, IT, key user, support lead, tư vấn phân hệ/tích hợp/dữ liệu trực xử lý theo mức độ ưu tiên |

**Điểm đáng chú ý:** SME phải tham gia nhiều giai đoạn nhưng cường độ thay đổi. Trong fit–gap, họ cần dự họp, giải thích và quyết định. Trong cấu hình, họ xác nhận mẫu. Trong UAT, họ trực tiếp chạy giao dịch và ký xác nhận. Trong cutover, họ hỗ trợ đối soát và xử lý ngoại lệ. Nếu chỉ đặt tên SME một lần ở đầu dự án, kế hoạch chưa phản ánh nhu cầu thực tế.

### 4.1. Các mốc cần khóa lịch nhân sự

Trước khi triển khai công việc chi tiết, nên chốt với lãnh đạo chức năng các mốc có nguy cơ thiếu người:

1. **Workshop fit–gap:** có mặt đúng chủ quy trình để quyết định yêu cầu và ngoại lệ.
2. **Design sign-off:** người có thẩm quyền duyệt thiết kế và quy tắc phân quyền.
3. **Vòng chuẩn bị và diễn tập dữ liệu:** chủ dữ liệu, kế toán, kho cùng kiểm tra kết quả đối soát.
4. **SIT/UAT:** key user được giải phóng khỏi công việc thường ngày và có phương án người thay thế.
5. **Cutover:** có lịch trực, đầu mối quyết định và nhân sự dự phòng theo ca.
6. **Hypercare:** người biết nghiệp vụ và kỹ thuật tiếp tục trực sau khi go-live; có cơ chế chuyển giao cho đội vận hành.

Các kỳ khóa sổ, kiểm kê, cao điểm bán hàng và nghỉ lễ phải xuất hiện như **ràng buộc lịch thực tế**. Không nên suy rằng nhân sự sẵn sàng chỉ vì họ còn tên trong danh sách dự án.

## 5. Xây dựng ma trận kỹ năng để bố trí đúng người

### 5.1. Chuẩn hóa mức năng lực

Một cách đánh giá đơn giản là gắn mức 0–3 cho từng năng lực:

| Mức | Ý nghĩa | Bằng chứng nên dùng |
| --- | --- | --- |
| **0 – Chưa có** | Chưa thực hiện được công việc | Chưa được đào tạo hoặc chưa có kinh nghiệm |
| **1 – Cơ bản** | Có thể thực hiện với hướng dẫn | Từng tham gia thao tác, chạy kịch bản mẫu |
| **2 – Độc lập** | Có thể thực hiện đầu việc và xử lý ngoại lệ thông thường | Đã hoàn thành đầu ra tương tự, có xác nhận chuyên môn |
| **3 – Dẫn dắt/phê duyệt chuyên môn** | Có thể hướng dẫn người khác, đánh giá giải pháp và xử lý tình huống khó | Đã thiết kế, triển khai hoặc chịu trách nhiệm kiểm soát trong thực tế |

Mức 3 về **chuyên môn** chưa mặc nhiên đồng nghĩa có **thẩm quyền phê duyệt** theo cơ cấu doanh nghiệp. Quyền phê duyệt phải được xác nhận riêng trong RACI hoặc ma trận quyền.

### 5.2. Ví dụ ma trận năng lực

*Bảng minh họa giả định; điểm là mức năng lực hiện tại, cần kiểm chứng bằng hồ sơ và đầu ra thực tế.*

| Vai trò/nhân sự | Quy trình mua hàng | Kế toán/đối soát | Dữ liệu & chuyển đổi | Tích hợp/API | Kiểm thử UAT | Đào tạo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SME mua hàng | 3 | 1 | 1 | 0 | 2 | 2 |
| SME tài chính | 1 | 3 | 2 | 0 | 2 | 1 |
| Data lead | 1 | 2 | 3 | 2 | 2 | 1 |
| Kỹ sư tích hợp | 1 | 0 | 2 | 3 | 2 | 0 |
| Key user kho | 2 | 1 | 1 | 0 | 3 | 2 |

Cách dùng ma trận:

- Gắn **mức yêu cầu** vào mỗi công việc. Ví dụ, người điều phối đối soát số dư đầu kỳ cần năng lực kế toán/đối soát mức 3 hoặc phải được người đạt mức đó giám sát và xác nhận.
- So sánh mức yêu cầu với mức đang có; xác định thiếu hụt, người dự phòng và lộ trình đào tạo.
- Với công việc có tính kiểm soát, bổ sung **thẩm quyền ký duyệt** và quy tắc phân tách nhiệm vụ.
- Đánh dấu năng lực chỉ có **một người sở hữu** (*single point of failure*), nhất là quy tắc giá vốn, tích hợp thanh toán, ETL và quản trị phân quyền.
- Kiểm tra công suất của cùng một nhân sự khi họ xuất hiện trong nhiều dòng công việc; ma trận không thay thế bảng phân bổ thời gian.

**Ma trận kỹ năng không phải bảng chấm điểm cá nhân.** Nó dùng để xác định năng lực dự án, lên kế hoạch học việc và giảm rủi ro phụ thuộc vào một người.

## 6. Ước lượng nhu cầu nhân sự theo đầu ra và công việc

### 6.1. Đi từ công việc, không đi từ số đầu người sẵn có

Lập danh sách gói công việc (WBS) cho từng phân hệ và luồng đầu-cuối: xác nhận quy trình, cấu hình, thiết lập vai trò, tích hợp, làm sạch dữ liệu, chạy kiểm thử, đào tạo, chuyển đổi và hỗ trợ. Với từng gói, ghi:

- Đầu ra và tiêu chí hoàn thành (ví dụ: “đối soát số dư kho đạt ngưỡng được phê duyệt”, không chỉ “chạy script dữ liệu”).
- Vai trò và mức kỹ năng tối thiểu; người chịu trách nhiệm cuối cùng.
- Khối lượng dự kiến theo **giờ công hoặc người-ngày/người-tuần**, số vòng lặp và giả định ước lượng.
- Mốc bắt đầu, kết thúc, điều kiện phụ thuộc, khả năng làm song song.
- Tỷ lệ người nội bộ và nhà cung cấp; yêu cầu bàn giao kiến thức.
- Rủi ro nguồn lực, phương án dự phòng và tác động lên ngân sách.

Ví dụ, nhu cầu kiểm thử không nên chỉ tính bằng số màn hình. Một luồng “tạo yêu cầu mua → phê duyệt → đặt hàng → nhập kho → nhận hóa đơn → ghi nhận công nợ” đòi hỏi nhân sự của nhiều phòng ban, thời gian chuẩn bị dữ liệu, tái kiểm thử khi sửa lỗi và người có quyền ký xác nhận. Tính nhu cầu theo *kịch bản và vòng kiểm thử*, không giả định tất cả kịch bản đều chạy thành công lần đầu.

### 6.2. Chọn đơn vị đo và giả định nhất quán

Quy ước trong ví dụ bài học: **1 người-tuần = 40 giờ công**, một tuần làm việc bình thường. Trong dự án thực tế, phải thay bằng lịch làm việc và quy chế lao động của đơn vị.

```text
Nhu cầu (người-tuần) = Tổng giờ công ước lượng / Giờ chuẩn mỗi tuần

Công suất (người-tuần) của một người trong giai đoạn
                      = Số tuần giai đoạn × FTE thực sự dành cho dự án

Chênh lệch theo kỹ năng, giai đoạn
                      = Công suất khả dụng - Nhu cầu
```

Ví dụ, một SME có thể dành 16 giờ mỗi tuần cho dự án, tương đương `16 / 40 = 0,4 FTE`. Trong 5 tuần, công suất dự kiến là `5 × 0,4 = 2 người-tuần` hoặc 80 giờ công.

**Lưu ý khi tính:** FTE dành cho dự án phải phản ánh thời gian thực sự có thể dành cho nhiệm vụ dự án sau các công việc vận hành đã biết. Nếu đã trừ họp định kỳ và nghỉ phép trong phần FTE, không tự ý trừ thêm một tỷ lệ “hiệu suất” lần hai. Nếu dự tính có thời gian không tạo ra đầu ra hoặc hệ số bất định, cần nêu rõ cách ước lượng để tránh tính hai lần.

Không được cộng công suất từ kỹ năng không thay thế nhau. Một tuần của kỹ sư tích hợp không tự biến thành một tuần UAT do SME tài chính cần thực hiện.

### 6.3. Phân bổ nhu cầu theo từng tuần

Dự toán tổng 30 người-tuần cho UAT không đủ để lập lịch nếu 20 người-tuần dồn vào hai tuần cuối. Bảng phân bổ nên chia ít nhất theo:

- **Giai đoạn hoặc tuần:** phát hiện điểm cao tải và đường găng.
- **Phân hệ và quy trình liên phòng ban:** tài chính, mua hàng, kho, bán hàng, v.v.
- **Kỹ năng:** vận hành nghiệp vụ, tư vấn ERP, dữ liệu, tích hợp, bảo mật, kiểm thử, đào tạo.
- **Nguồn cung:** người nội bộ, nhà cung cấp, chuyên gia thuê ngoài, nhân sự dự phòng.
- **Cam kết thực tế:** FTE được quản lý trực tiếp xác nhận, không chỉ là mong muốn của PM.

Một bảng “nhu cầu – công suất” theo tuần cho từng kỹ năng hữu ích hơn biểu đồ tổng số người toàn dự án, vì cho thấy **thời điểm và nguyên nhân** thiếu hụt.

## 7. Tình huống mẫu: phát hiện và xử lý thiếu SME tài chính

*Toàn bộ tình huống dưới đây là giả định phục vụ học tập, không phải số liệu chuẩn cho mọi dự án.*

Doanh nghiệp triển khai ERP cho mua hàng, kho và kế toán trong kế hoạch **18 tuần** tính từ khi bước vào thiết kế chi tiết. Một SME tài chính hiểu chính sách hạch toán, số dư đầu kỳ và kiểm soát chứng từ được phân bổ theo từng giai đoạn như sau:

| Giai đoạn | Số tuần | FTE SME tài chính đã cam kết | Công suất khả dụng (người-tuần) | Nhu cầu ước lượng (người-tuần) | Chênh lệch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thiết kế và xác nhận quy trình (tuần 1–4) | 4 | 0,25 | 1,0 | 0,8 | +0,2 |
| Cấu hình, tích hợp và SIT (tuần 5–10) | 6 | 0,30 | 1,8 | 2,3 | **−0,5** |
| UAT và chuẩn bị cutover (tuần 11–14) | 4 | 0,65 | 2,6 | 3,2 | **−0,6** |
| Cutover và hypercare (tuần 15–18) | 4 | 0,40 | 1,6 | 1,5 | +0,1 |
| **Tổng** | **18** | — | **7,0** | **7,8** | **−0,8** |

Cách tính cho giai đoạn UAT: `4 tuần × 0,65 FTE = 2,6 người-tuần`. Nhu cầu 3,2 người-tuần tạo ra thiếu hụt `3,2 − 2,6 = 0,6 người-tuần`.

Mặc dù tổng thiếu hụt ròng chỉ **0,8 người-tuần**, hai giai đoạn cao tải cần bù trực tiếp **0,5 + 0,6 = 1,1 người-tuần**. Phần công suất dư 0,3 người-tuần ở thiết kế và hypercare không thể tự động “chuyển” sang giai đoạn SIT hoặc UAT đã đi qua. Chỉ một số công việc có thể làm sớm, ví dụ chuẩn bị test case hoặc dữ liệu thử, sau khi được xác nhận là phù hợp.

### 7.1. Ba hướng xử lý có điều kiện

**Phương án A – Tăng thời gian SME đang có:** cấp quản lý đồng ý chuyển bớt công việc thường ngày để SME tăng thêm 0,1 FTE trong sáu tuần SIT, bổ sung `6 × 0,1 = 0,6 người-tuần`; và tăng 0,15 FTE trong bốn tuần UAT, bổ sung `4 × 0,15 = 0,6 người-tuần`. Năng lực mới đủ để bù nhu cầu định lượng ở cả hai giai đoạn nếu lịch làm việc, giờ kiểm thử và sức chịu tải cá nhân phù hợp.

**Phương án B – Bổ sung người đúng năng lực:** huy động một SME tài chính khác 0,25 FTE trong hai tuần cao tải SIT (0,5 người-tuần) và một key user đạt năng lực UAT cần thiết 0,3 FTE trong hai tuần UAT (0,6 người-tuần). Hai người này phải làm được **đúng phần việc được giao**; người chạy kiểm thử thay thế chưa chắc có thẩm quyền ký phê duyệt kết quả đối soát.

**Phương án C – Điều chỉnh lịch/phạm vi công việc:** chuẩn bị dữ liệu, kịch bản và chứng từ sớm; chuyển một số báo cáo tùy chọn sang đợt sau; sắp xếp phiên kiểm thử liên phòng ban tránh trùng kỳ khóa sổ. Chỉ chuyển công việc khi không ảnh hưởng phụ thuộc kỹ thuật, chất lượng nghiệm thu hoặc phạm vi bắt buộc.

Cả ba phương án đều phải đánh giá chi phí tăng thêm, ảnh hưởng tới lịch chung và mức sẵn sàng của nghiệp vụ. Nếu cần thuê ngoài, không chỉ tính phí tư vấn mà còn tính thời gian nội bộ để giải thích quy trình, cấp quyền và đánh giá kết quả. Nhà cung cấp có thể tăng công suất cấu hình, nhưng không thay thế thẩm quyền phê duyệt chính sách kế toán.

### 7.2. Kiểm tra tính khả thi ngoài phép tính

Ngay cả khi bảng công suất cân bằng, PM còn phải xác nhận:

- Trong **tuần cao điểm UAT**, SME có thể dự đủ phiên kiểm thử theo lịch liên phòng ban hay không?
- Người dự phòng có hiểu ngoại lệ thật, có quyền truy cập đúng môi trường và dữ liệu thử không?
- Cơ chế ký duyệt nghiệp vụ và kết quả đối soát có được bảo đảm?
- Có thời gian sửa lỗi và kiểm thử lại, hay toàn bộ công suất đã dồn cho chạy thử lần đầu?
- Khi SME vắng mặt, ai phân loại lỗi giữa cấu hình sai, dữ liệu sai và quy trình chưa rõ?

Đây là lý do phải quản lý **công suất theo kỹ năng và tuần**, sau đó xác minh bằng lịch và điều kiện công việc thực tế.

## 8. Ma trận trách nhiệm và cơ chế quyết định

RACI hỗ trợ phân biệt người trực tiếp làm và người chịu trách nhiệm cuối cùng. Quy ước: **R** = thực hiện; **A** = chịu trách nhiệm/phê duyệt cuối cùng; **C** = tham vấn; **I** = nhận thông tin. Một hoạt động nên có đầu mối **A** rõ ràng theo cơ chế tổ chức; A không phải là người luôn trực tiếp thực hiện.

Bảng dưới là **ví dụ minh họa**, doanh nghiệp cần xác định chức danh thực tế, quy chế phê duyệt và cách xử lý trường hợp phân tách nhiệm vụ.

| Quyết định/đầu ra | Chủ quy trình | PM | Đội ERP/IT | Chủ dữ liệu | Ban chỉ đạo |
| --- | --- | --- | --- | --- | --- |
| Phê duyệt quy trình nghiệp vụ đích | **A/R** | I | C | C | I |
| Kế hoạch và điều phối nguồn lực dự án | C | **A/R** | C | C | I |
| Thiết kế/cấu hình kỹ thuật theo yêu cầu đã duyệt | C | I | **A/R** | C | I |
| Xác nhận dữ liệu nguồn và kết quả đối soát | C | I | R | **A** | I |
| Nghiệm thu UAT của quy trình | **A** | I | C | C | I |
| Quyết định go/no-go chung của dự án | C | R | C | C | **A** |

Trong tổ chức thực tế, “đội ERP/IT” phải tiếp tục tách thành kiến trúc sư, tư vấn phân hệ, tích hợp, an ninh và vận hành khi cần; “chủ quy trình” phải tách theo từng nghiệp vụ. Bảng tổng hợp ở đây dùng để minh họa thẩm quyền, không thay thế ma trận chi tiết hay việc kiểm soát độc lập đối với quyền truy cập và số liệu tài chính.

Một số quyết định phải có **hạn phản hồi**: chốt ngoại lệ fit–gap, duyệt mapping dữ liệu, chấp nhận mức độ nghiêm trọng của lỗi, xác nhận UAT và cho phép cắt sang hệ thống mới. Nếu người có thẩm quyền không thể tham gia, cần chỉ định người được ủy quyền trước mốc quyết định, đúng quy chế nội bộ.

## 9. Điều phối nhân sự nội bộ, nhà cung cấp và bàn giao kiến thức

### 9.1. Phân định đầu việc có thể thuê và phần doanh nghiệp phải sở hữu

Tư vấn và nhà thầu có thể cung cấp phương pháp, kỹ năng sản phẩm, phát triển tích hợp hoặc công cụ di chuyển dữ liệu. Tuy nhiên, doanh nghiệp phải duy trì sở hữu đối với:

- Mục tiêu và phạm vi nghiệp vụ.
- Quy tắc phê duyệt, kiểm soát nội bộ và chấp nhận rủi ro.
- Chất lượng, quyền sở hữu và quyết định chấp nhận dữ liệu.
- Ký nghiệm thu quy trình thực tế.
- Khả năng vận hành, hỗ trợ và phát triển hệ thống sau khi nhà thầu rời dự án.

Trong hợp đồng và kế hoạch triển khai, cần rõ **vai trò chủ chốt, năng lực yêu cầu, mức huy động, thời điểm cần có mặt và quy trình thay thế**. Chỉ mô tả “5 chuyên gia tham gia triển khai” là chưa đủ nếu không xác định họ phụ trách phân hệ, tích hợp hay dữ liệu, có phải nhân sự toàn thời gian và có bảo đảm hiện diện khi SIT/UAT hay không.

### 9.2. Lập kế hoạch chuyển giao theo giai đoạn

Không nên chờ cuối dự án mới chuyển giao cho IT và key user nội bộ. Cần đưa hoạt động chuyển giao vào kế hoạch nhân sự từ sớm:

| Giai đoạn | Hoạt động chuyển giao | Bằng chứng |
| --- | --- | --- |
| Thiết kế | Đội nội bộ tham gia phân tích fit–gap, nắm lý do lựa chọn cấu hình | Tài liệu thiết kế, nhật ký quyết định được đồng xác nhận |
| Cấu hình/tích hợp | Kỹ thuật nội bộ quan sát, thực hành kiểm tra lỗi và quy trình triển khai | Tài liệu cấu hình, API, hướng dẫn theo dõi tích hợp |
| SIT/UAT | Key user tự chạy kịch bản, ghi lỗi, xác nhận kết quả | Nhật ký kiểm thử, kịch bản được duy trì bởi đội nội bộ |
| Cutover | Đội vận hành tập diễn tập chuyển đổi, kiểm tra đối soát và khôi phục | Runbook, checklist, biên bản diễn tập |
| Hypercare | Đội nội bộ tiếp nhận sự cố theo mức độ, nhà cung cấp hỗ trợ escalations | Danh mục tri thức, người sở hữu ticket, biên bản bàn giao |

**Tiêu chí chuyển giao** là người nhận có thể hoàn thành nhiệm vụ trong môi trường phù hợp, không chỉ đã dự buổi hướng dẫn.

### 9.3. Kiểm soát phụ thuộc vào một cá nhân

Với mỗi công việc trọng yếu, ghi rõ **người chính**, **người dự phòng**, **tài liệu bắt buộc**, **quyền truy cập**, **năng lực tối thiểu**, **cơ chế gọi hỗ trợ**. Nếu chỉ có một chuyên gia biết cơ chế đối soát tồn kho, cần cho người thứ hai tham gia diễn tập dữ liệu và ghi lại các quy tắc xử lý sai lệch trước tuần cutover. Khi thay người, cần có bàn giao có bằng chứng và người tiếp nhận thực hành lại nhiệm vụ.

## 10. Liên kết kế hoạch nhân sự với ngân sách, tiến độ và rủi ro

Nhân sự là một phần của **Ngân sách và nguồn lực**, vì vậy thay đổi mức huy động ảnh hưởng cả chi phí thực chi, chi phí cơ hội và rủi ro đạt mốc.

### 10.1. Dự toán chi phí theo từng loại nguồn lực

Một mô hình sơ bộ:

```text
Chi phí nhân sự trực tiếp (dự tính)
= Tổng [Số giờ thuê ngoài của từng vai trò × Đơn giá tương ứng]
  + Các chi phí phát sinh được thỏa thuận (nếu có)

Chi phí nội bộ quy đổi (phục vụ phân tích)
= Tổng [Giờ công nội bộ × Chi phí phân bổ/giờ]

Nhu cầu dự phòng nguồn lực
= Những rủi ro thiếu người đã được nhận diện
  × Phương án ứng phó và chi phí ước lượng tương ứng
```

Khoản nội bộ quy đổi có thể chỉ phục vụ phân tích chi phí cơ hội, không nhất thiết là khoản giải ngân bổ sung. Cần quy định rõ trong dự toán để tránh cộng trùng chi phí đã nằm trong ngân sách nhân sự thường xuyên. Chi phí tư vấn tăng thêm phải tuân theo điều khoản hợp đồng và quy trình phê duyệt thay đổi.

Không nên “giải quyết” thiếu người bằng tăng ca kéo dài mà không đánh giá giới hạn sức khỏe, chất lượng quyết định, lỗi kiểm thử và khả năng duy trì vận hành. Nếu người dùng nội bộ phải tham gia UAT trong kỳ khóa sổ, nhu cầu thay thế công việc vận hành có thể quan trọng không kém chi phí tư vấn.

### 10.2. Phân loại rủi ro nguồn lực

| Rủi ro | Tín hiệu sớm | Phương án dự phòng |
| --- | --- | --- |
| SME không được giải phóng theo cam kết | Liên tục hủy workshop, UAT chậm, nhiều quyết định chưa chốt | Bảo trợ điều hành làm việc với trưởng bộ phận; ấn định FTE, người dự phòng và thời hạn |
| Thiếu năng lực dữ liệu | Mapping sai, nhiều vòng chuyển đổi vẫn lệch số dư | Giao chủ dữ liệu, thêm người làm sạch và người chuyên môn đối soát; tăng diễn tập |
| Phụ thuộc nhân sự nhà cung cấp | Chuyên gia chính đổi dự án hoặc thiếu mặt ở SIT | Yêu cầu nhân sự thay thế đáp ứng tiêu chí; bàn giao có xác nhận; điều chỉnh lịch phụ thuộc |
| Thiếu người kiểm thử liên phòng ban | Test case không được chạy đủ chuỗi, lỗi phát hiện quá muộn | Đặt lịch kiểm thử xuyên phòng ban và dự phòng key user ngay trong kế hoạch |
| Đội vận hành chưa tiếp nhận | Không xử lý được sự cố khi nhà cung cấp giảm hiện diện | Đào tạo theo sự cố, diễn tập runbook, mở giai đoạn đồng vận hành có tiêu chí kết thúc |
| Xung đột giữa trách nhiệm và quyền | Không ai ký duyệt dữ liệu, vai trò hoặc quy trình | Cập nhật RACI, chỉ định cấp quyết định và quy tắc ủy quyền |

## 11. Theo dõi và cập nhật kế hoạch nhân sự trong quá trình triển khai

Kế hoạch phải được cập nhật khi phạm vi, lịch kiểm thử, khối lượng lỗi, chất lượng dữ liệu hoặc người phụ trách thay đổi. Nhịp quản trị có thể là **hằng tuần** khi triển khai bình thường và **hằng ngày** trong đợt cutover/hypercare nếu mức rủi ro yêu cầu.

Một bảng điều hành đơn giản có thể gồm:

| Trường dữ liệu | Mục đích quản trị |
| --- | --- |
| Giai đoạn/tuần và gói công việc | Xác định thời điểm và đầu ra cần người |
| Vai trò, kỹ năng tối thiểu, người chính/dự phòng | Kiểm soát độ phủ năng lực và phụ thuộc cá nhân |
| Nhu cầu FTE, FTE cam kết, FTE thực tế | Phát hiện thiếu công suất theo vai trò và thời điểm |
| Đầu ra cần nghiệm thu và người phê duyệt | Tránh hoàn thành công việc kỹ thuật nhưng thiếu quyết định nghiệp vụ |
| Rủi ro, hành động, chủ sở hữu, hạn xử lý | Kết nối chênh lệch nguồn lực với quyết định |
| Chi phí dự báo và thay đổi đã duyệt | Kiểm soát tác động ngân sách |
| Trạng thái kỹ năng/chuyển giao | Đánh giá sẵn sàng vận hành sau go-live |

Các chỉ số có ích hơn đếm tổng nhân sự bao gồm:

1. **Độ phủ năng lực trọng yếu:** tỷ lệ vai trò/nhiệm vụ quan trọng có người đủ mức kỹ năng và người dự phòng đã xác nhận.
2. **Chênh lệch công suất:** nhu cầu trừ FTE khả dụng theo từng tuần và từng vai trò.
3. **Tỷ lệ hiện diện đúng mốc:** số phiên fit–gap, SIT, UAT, diễn tập dữ liệu có đủ người cần thiết.
4. **Thời gian chờ quyết định:** thời gian từ khi đề nghị phê duyệt tới khi có quyết định hợp lệ.
5. **Tiến độ nghiệm thu gắn với kỹ năng:** đầu ra hoàn thành đạt tiêu chí, thay vì chỉ báo cáo giờ công đã sử dụng.
6. **Độ sẵn sàng tiếp nhận:** tỷ lệ key user tự hoàn thành kịch bản, đội vận hành tự xử lý tình huống trong runbook.

Ngưỡng cảnh báo phải do dự án thống nhất dựa trên mức độ quan trọng và các mốc thực tế. Có thể phát hiện quá tải bằng cách so sánh công suất tuần của một người với **tổng các nhiệm vụ trên mọi luồng**, không cộng từng bảng phân hệ riêng biệt mà quên người đó đang tham gia nhiều nơi.

### 11.1. Quy trình xử lý khi phát hiện thiếu kỹ năng

```mermaid
flowchart TD
    A[Nhận diện đầu ra và mốc bị đe dọa] --> B[Định lượng nhu cầu theo kỹ năng và tuần]
    B --> C[Đối chiếu FTE, lịch, thẩm quyền và người dự phòng]
    C --> D{Có đủ người đúng kỹ năng đúng mốc?}
    D -->|Có| E[Chốt cam kết, lịch và tiêu chí hoàn thành]
    D -->|Không| F[Đánh giá tái phân bổ, đào tạo, thuê ngoài hoặc chia đợt]
    F --> G[Phân tích chi phí, tiến độ, chất lượng và rủi ro]
    G --> H{Cấp có thẩm quyền phê duyệt?}
    H -->|Có| I[Cập nhật baseline, RACI và lịch huy động]
    H -->|Chưa| J[Điều chỉnh phương án hoặc báo cáo quyết định]
    J --> G
    I --> E
    E --> K[Theo dõi bằng đầu ra và bằng chứng nghiệm thu]
```

Một điều chỉnh nguồn lực chỉ hoàn tất khi lịch, phạm vi, ngân sách, trách nhiệm và phụ thuộc được cập nhật đồng bộ. Thêm tên người vào file nhưng chưa có cam kết từ quản lý trực tiếp chưa phải là giải quyết được thiếu hụt.

## 12. Mẫu kế hoạch nhân sự có thể áp dụng ngay

Mỗi dòng thể hiện **một nhóm việc – một kỹ năng – một giai đoạn**. Có thể mở rộng thành các dòng theo tuần để quản lý chi tiết.

| Gói việc/giai đoạn | Kỹ năng và mức tối thiểu | Người chính / dự phòng | Nhu cầu | Cam kết | Người phê duyệt đầu ra | Đầu ra và điểm kiểm soát |
| --- | --- | --- | --- | --- | --- | --- |
| Thiết kế quy trình mua hàng | Phân tích nghiệp vụ mua hàng mức 3 | Chủ quy trình mua hàng / SME được ủy quyền | 0,5 FTE × 4 tuần | 0,5 FTE × 4 tuần | Chủ quy trình | Quy trình đích và ngoại lệ đã ký |
| Mapping dữ liệu hàng tồn | Data mapping mức 2; kiểm soát số dư mức 3 | Data lead / người phụ trách dữ liệu dự phòng | 0,8 FTE × 3 tuần | 0,6 FTE × 3 tuần | Chủ dữ liệu và bộ phận được phân quyền | Mapping, kết quả đối soát; **thiếu 0,6 người-tuần** |
| SIT mua hàng–kho–kế toán | Kiểm thử tích hợp mức 2; hiểu nghiệp vụ đầu-cuối | Test lead / key user đã đào tạo | 1,0 FTE × 2 tuần | 1,0 FTE × 2 tuần | Test lead theo tiêu chí SIT | Kết quả luồng liên phòng ban và danh sách lỗi |
| Diễn tập cutover | Cutover, dữ liệu, kiểm tra vận hành | Cutover lead / người thay thế đã diễn tập | 1,5 FTE × 1 tuần, tổng nhiều vai trò | Chưa xác nhận đầy đủ | Ban chỉ đạo theo quy chế | Biên bản diễn tập, thời gian thực tế, phương án quay lui |

Ví dụ ở dòng thứ hai: nhu cầu `0,8 × 3 = 2,4 người-tuần`, cam kết `0,6 × 3 = 1,8 người-tuần`; phần thiếu là **0,6 người-tuần**. Dòng thứ tư nêu **tổng nhiều vai trò**, vì thế phải phân rã tiếp để bảo đảm từng kỹ năng phục vụ cutover đều có mặt. Đây là bảng khởi đầu để thảo luận; dự án thật cần danh sách người, tuần cụ thể và quyết định huy động có hiệu lực.

## 13. Bài tập thực hành

**Đề bài.** Một doanh nghiệp chuẩn bị UAT ERP liên phòng ban trong bốn tuần. Luồng “đặt hàng → nhập kho → ghi nhận hóa đơn → đối soát công nợ” có nhu cầu:

| Vai trò | Nhu cầu trong 4 tuần | Nhân sự hiện có và cam kết |
| --- | ---: | --- |
| SME mua hàng | 2,0 người-tuần | 1 người × 0,50 FTE × 4 tuần |
| SME kho | 3,0 người-tuần | 2 người × 0,25 FTE × 4 tuần |
| SME tài chính | 2,4 người-tuần | 1 người × 0,60 FTE × 4 tuần |
| Test lead | 2,0 người-tuần | 1 người × 0,50 FTE × 4 tuần |

Trong tuần 3, SME tài chính còn phải tham gia khóa sổ nên chỉ có thể dành 0,20 FTE cho UAT trong **riêng tuần đó**; ba tuần còn lại vẫn giữ 0,60 FTE. Một nhân sự kho bổ sung có thể tham gia 0,25 FTE trong bốn tuần, nhưng chưa từng chạy quy trình trên ERP. Chỉ chủ quy trình kho có quyền phê duyệt UAT của phần kho.

Hãy thực hiện:

1. Tính công suất theo từng vai trò khi chưa xét sự thay đổi lịch khóa sổ, và xác định phần thiếu.
2. Tính lại công suất SME tài chính sau khi xét tuần 3; có còn đáp ứng nhu cầu 2,4 người-tuần hay không?
3. Nhân sự kho bổ sung có đủ giải quyết toàn bộ phần thiếu công suất kho không? Cần điều kiện gì trước khi huy động?
4. Xác định ai nên thực hiện kiểm thử, ai có quyền phê duyệt UAT kho và những nhiệm vụ không thể tự động giao cho tư vấn ERP.
5. Đề xuất ít nhất hai phương án xử lý thiếu nguồn lực mà không bỏ các kiểm soát cốt lõi.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Mua hàng: `1 × 0,50 × 4 = 2,0` người-tuần, đủ. Kho: `2 × 0,25 × 4 = 2,0`, thiếu `3,0 − 2,0 = 1,0`. Tài chính ban đầu: `1 × 0,60 × 4 = 2,4`, đủ theo tổng công suất. Test lead: `1 × 0,50 × 4 = 2,0`, đủ.
2. Tài chính thực tế: `3 × 0,60 + 1 × 0,20 = 2,0` người-tuần, thiếu `2,4 − 2,0 = 0,4`. Đặc biệt phải kiểm tra lịch phiên kiểm thử liên quan tài chính trong tuần 3.
3. Người kho bổ sung tạo thêm `1 × 0,25 × 4 = 1,0` người-tuần, vừa đủ theo phép tính. Tuy nhiên, phải được đào tạo và chứng minh có thể chạy kịch bản, có quyền truy cập phù hợp, có thể tham gia đúng tuần và có người hỗ trợ xử lý ngoại lệ.
4. Key user/SME kho có thể trực tiếp chạy kịch bản; **chủ quy trình kho** hoặc người được ủy quyền đúng quy chế ký phê duyệt UAT. Tư vấn ERP có thể hỗ trợ cấu hình, điều tra lỗi và hướng dẫn, nhưng không tự thay doanh nghiệp xác nhận sự đúng đắn của nghiệp vụ, dữ liệu hay rủi ro được chấp nhận.
5. Ví dụ: giải phóng thêm SME tài chính ngoài tuần khóa sổ; đào tạo và bố trí key user kho; chuẩn bị test case/dữ liệu trước UAT; điều chỉnh lịch phiên phụ thuộc để đủ người liên phòng ban; tách chức năng tùy chọn sang đợt sau nếu được phê duyệt. Cần cập nhật ngân sách và lịch, cũng như bảo đảm đủ bằng chứng nghiệm thu.

</details>

## 14. Những lỗi lập kế hoạch thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đếm tổng số người, không xét kỹ năng | Nhiều người nhưng không ai giải quyết được lỗi dữ liệu hoặc nghiệp vụ | Lập ma trận kỹ năng và yêu cầu tối thiểu cho từng gói việc |
| Phân bổ cùng một SME 100% ở hai phân hệ | Lịch bất khả thi, họp/UAT liên tục trễ | Gộp nhu cầu của một người trên toàn dự án theo từng tuần |
| Xem tên trong danh sách là cam kết tham gia | Người chủ chốt bị công việc thường ngày kéo đi | Xác nhận FTE và lịch với quản lý trực tiếp, có dự phòng |
| Không tách người làm và người phê duyệt | Nghiệm thu thiếu thẩm quyền, rủi ro kiểm soát nội bộ | Xác lập RACI và quyền ký duyệt theo quy chế |
| Bố trí SME chủ yếu ở fit–gap, thiếu ở UAT | Cấu hình có nhưng không chứng minh được nghiệp vụ chạy đúng | Tăng huy động SME/key user ở giai đoạn thử nghiệm và cutover |
| Chỉ lập lịch tới ngày go-live | Thiếu người xử lý sự cố và tiếp quản vận hành | Dự trù hypercare, chuyển giao kỹ năng và tiêu chí kết thúc hỗ trợ |
| Thay người nhà cung cấp mà không bàn giao | Mất kiến thức thiết kế, chậm sửa lỗi và kiểm thử | Điều khoản nhân sự chủ chốt, bàn giao có bằng chứng và nghiệm thu kỹ năng |

Trong dự án ERP, một kế hoạch nhân sự đáng tin cậy phải cho thấy **đúng kỹ năng, đúng người, đúng thời điểm, đúng công suất và đúng thẩm quyền**. Nó kết nối trực tiếp mục tiêu nghiệp vụ với khảo sát fit–gap, thiết kế, cấu hình, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Khi cập nhật theo từng giai đoạn và dựa trên đầu ra có thể kiểm chứng, kế hoạch nhân sự trở thành công cụ điều hành để bảo vệ ngân sách, tiến độ và chất lượng nghiệm thu.

