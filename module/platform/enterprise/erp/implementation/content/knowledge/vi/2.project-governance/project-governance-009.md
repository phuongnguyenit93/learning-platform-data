# Phân bổ thời gian thực tế của người dùng nghiệp vụ cho dự án ERP

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **cam kết nhân sự trên danh sách dự án** khác với **thời gian thực tế mà người dùng nghiệp vụ có thể dành cho dự án**.
2. Ước tính nhu cầu công sức của người dùng nghiệp vụ theo đầu việc, vai trò và từng giai đoạn triển khai ERP.
3. Tính công suất tham gia theo người–tuần, nhận diện thiếu hụt và lập phương án thay thế hoặc giảm công việc vận hành thường nhật (*business as usual* – **BAU**).
4. Xây dựng lịch tham gia có xác nhận của quản lý trực tiếp, chủ quy trình và quản lý dự án; theo dõi chênh lệch và xử lý xung đột ưu tiên.
5. Liên kết phân bổ nguồn lực với những mốc có rủi ro cao: khảo sát quy trình, phân tích chênh lệch (*fit-gap*), di chuyển dữ liệu, kiểm thử chấp nhận người dùng (*UAT*), chuyển đổi vận hành (*cutover*) và hỗ trợ sau triển khai (*hypercare*).

Bài thuộc chương **Quản trị dự án** của **ERP_IMPLEMENTATION**. Trong dự án lập kế hoạch và triển khai ERP, người dùng nghiệp vụ không chỉ tiếp nhận phần mềm; họ cung cấp yêu cầu, xác nhận quy trình, kiểm tra dữ liệu, thử nghiệm phối hợp liên phòng ban và chịu trách nhiệm cho kết quả vận hành. Vì vậy, lịch của họ là một **nguồn lực phải quản trị** cùng với ngân sách, phạm vi và tiến độ.

## 1. Vì sao người dùng nghiệp vụ thường trở thành nút thắt của dự án?

Trong dự án ERP, đội kỹ thuật và đối tác triển khai có thể cấu hình chức năng, xây dựng tích hợp và chuẩn bị môi trường. Tuy nhiên, họ không thể thay doanh nghiệp xác nhận mọi quyết định nghiệp vụ, chẳng hạn:

- Đơn mua hàng vượt hạn mức do ai duyệt và ngoại lệ được ghi nhận thế nào?
- Hàng nhận thiếu được ghi sổ kho, đối chiếu hóa đơn và theo dõi công nợ ra sao?
- Mã vật tư, đơn vị tính và danh sách nhà cung cấp nào là dữ liệu chính thức?
- Một người có được vừa tạo nhà cung cấp vừa duyệt thanh toán không?
- Khi UAT phát hiện lệch số dư, ai quyết định quy tắc đối soát và chấp nhận cách khắc phục?

Các câu hỏi cần **chủ quy trình**, **người dùng chủ chốt** (*key user*) hoặc **chuyên gia nghiệp vụ** (*subject matter expert – SME*) tham gia. Họ thường đồng thời phải chốt doanh số, mua hàng, quản lý tồn, khóa sổ và xử lý sự cố hiện hữu. Nếu dự án chỉ ghi “bộ phận kế toán cử một người tham gia 30%” mà không giảm khối lượng công việc thường nhật, kế hoạch rất dễ bị quá tải.

Hệ quả thường thấy là khảo sát bị hoãn, quyết định fit-gap tồn đọng, dữ liệu được kiểm tra muộn, kịch bản UAT không được thực hiện đủ, lỗi không được kiểm thử lại và cutover phải đưa ra quyết định trong tình trạng thiếu bằng chứng.

**Nguyên tắc quản trị:** một nguồn lực chỉ được coi là đã phân bổ khi biết **ai tham gia, làm đầu việc gì, vào tuần nào, bao nhiêu giờ, công việc BAU nào được thay thế và ai phê duyệt việc giải phóng thời gian đó**.

## 2. Các khái niệm phải tách bạch

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Nhu cầu công sức** (*effort demand*) | Số giờ thực hiện đầu việc, tính cả chuẩn bị, phối hợp, xem xét và làm lại dự kiến | UAT kho cần 18 giờ/người/tuần |
| **Công suất khả dụng** (*available capacity*) | Số giờ người đó thực sự có thể dành cho ERP sau khi trừ BAU, cam kết khác và dự phòng | Nhân viên kho còn 6 giờ/tuần |
| **Phân bổ được xác nhận** (*committed allocation*) | Phần công suất đã được quản lý trực tiếp và dự án thống nhất dành cho đầu việc cụ thể | Quản lý kho phê duyệt 12 giờ trong tuần UAT |
| **Mức sử dụng thực tế** (*actual effort*) | Số giờ đã dùng và kết quả đầu ra sau khi thực hiện | Đã dùng 10 giờ, hoàn tất 7/10 kịch bản |
| **Thời gian lịch** (*elapsed time*) | Khoảng thời gian từ lúc bắt đầu đến khi kết thúc, có thể gồm thời gian chờ | Phê duyệt quy tắc mất 5 ngày dù chỉ cần 1 giờ xem xét |

**Công sức không đồng nghĩa với thời lượng dự án.** Một chủ quy trình có thể chỉ cần 2 giờ quyết định nhưng nếu không sắp được lịch trong 2 tuần, cấu hình phụ thuộc vẫn bị chặn. Ngược lại, đặt 20 giờ UAT vào lịch không đảm bảo người dùng hoàn thành đủ kịch bản.

Tương tự, **30% FTE (full-time equivalent)** chỉ có ý nghĩa khi nêu rõ chuẩn giờ, giai đoạn và cơ chế giải phóng công việc. Nếu doanh nghiệp dùng chuẩn 40 giờ/tuần, 30% tương đương 12 giờ/tuần **theo giả định chuẩn đó**. Không thể suy ra người ấy thực sự rảnh 12 giờ nếu nhiệm vụ hiện tại vẫn chiếm gần cả tuần.

## 3. Ai cần được dành thời gian, và dành cho điều gì?

| Nhóm vai trò | Việc cần thời gian thực tế | Không nên đánh đồng với |
|---|---|---|
| **Nhà bảo trợ / Ban chỉ đạo** | Chốt ưu tiên, ngân sách, nguồn lực, xung đột liên phòng ban, quyết định chuyển giai đoạn | Chỉ tham dự họp khởi động |
| **Chủ quy trình** (*process owner*) | Duyệt quy trình đích, quy tắc kiểm soát, quyết định gap, tiêu chí nghiệp vụ và nghiệm thu | Chỉ nhận bản trình bày để tham khảo |
| **Key user / SME** | Khảo sát chi tiết, kiểm tra cấu hình, chuẩn bị dữ liệu, thiết kế/chạy UAT, rà lỗi, hướng dẫn đồng nghiệp | Chỉ có tên trong nhóm dự án |
| **Chủ dữ liệu / người quản lý danh mục** | Chuẩn hóa mã, quyết định quy tắc làm sạch, đối soát lần chuyển thử và chuyển chính thức | Chỉ giao file Excel cho IT |
| **Người dùng cuối** | Tham gia phỏng vấn chọn lọc, đào tạo, chạy thử tình huống đúng vai trò, tiếp nhận quy trình mới | Thay thế trách nhiệm UAT của chủ quy trình |
| **Quản lý trực tiếp của nhân sự được phân bổ** | Bố trí người thay việc BAU, xác nhận lịch, xử lý đỉnh tải và kỳ nghỉ | Chỉ nhận email thông báo nhân sự tham gia |

Một người có thể kiêm nhiều vai trò, nhưng khi lập lịch phải **cộng tất cả công việc thực tế của người đó** và kiểm tra xung đột với nhiệm vụ thường nhật. Không được cộng công suất như thể “trưởng kho” và “key user kho” là hai người khác nhau khi đó là cùng một nhân viên.

Trong ERP, việc phân bổ cần được xác nhận theo **từng quy trình đầu–cuối**, ví dụ mua hàng → nhận hàng → đối chiếu hóa đơn → thanh toán. Chỉ bố trí đại diện mua hàng mà thiếu người kho và kế toán vào đúng phiên kiểm thử sẽ khiến buổi kiểm thử tích hợp không thể kết luận.

## 4. Ước tính nhu cầu theo sản phẩm bàn giao, không theo số cuộc họp

Bắt đầu từ danh sách công việc (*work breakdown structure – WBS*) và các đầu ra cần người nghiệp vụ xác nhận. Đối với mỗi công việc, ghi rõ:

1. **Đầu ra cần đạt:** sơ đồ quy trình được duyệt, bảng gap có quyết định, bộ dữ liệu đối soát, bộ kịch bản UAT có kết quả...
2. **Vai trò và người cụ thể:** ai thực hiện, ai ra quyết định, ai cần phối hợp.
3. **Giờ công ước tính:** chuẩn bị, thực hiện, tổng hợp kết quả, rà soát và sửa/làm lại hợp lý.
4. **Tuần thực hiện và hạn quyết định:** đặc biệt khi có phụ thuộc từ các nhóm khác.
5. **Điều kiện đầu vào:** môi trường kiểm thử, dữ liệu, hướng dẫn, bộ tình huống, quyền truy cập, đối tác liên quan.
6. **Đơn vị đo hoàn tất:** phiên khảo sát được xác nhận; số kịch bản thực thi có bằng chứng; số lỗi được kiểm thử lại; biên bản duyệt.

### Ví dụ lập dự toán cho một key user kho

Số giờ dưới đây **chỉ để minh họa cách tính**, không phải tỷ lệ chuẩn cho mọi dự án.

| Đầu việc trong tuần UAT | Cách ước tính | Giờ |
|---|---|---:|
| Đọc kịch bản và chuẩn bị dữ liệu | 2 giờ | 2 |
| Chạy 6 kịch bản nhập/xuất/chuyển kho | 6 × 1,5 giờ | 9 |
| Ghi bằng chứng và lập lỗi | 3 giờ | 3 |
| Phối hợp giải thích lỗi với mua hàng/kế toán | 2 giờ | 2 |
| Kiểm thử lại các lỗi đã sửa | 2 giờ dự kiến | 2 |
| **Tổng nhu cầu** | | **18** |

Nếu dự án chỉ đặt lịch họp UAT 9 giờ, thì đã **bỏ sót một nửa công sức** trong ví dụ: chuẩn bị, đối chiếu, xử lý lỗi và kiểm thử lại. Với lỗi chưa xác định được số lượng, ước tính phải ghi rõ giả định và cập nhật theo thực tế. Không nên mặc định dự phòng nào cũng đủ cho mọi đợt sửa lỗi.

Một kịch bản UAT còn cần xác định **môi trường, dữ liệu đầu vào, kết quả mong đợi, vai trò thực hiện, bằng chứng và điều kiện đạt/không đạt**. Giờ công nên được dự toán từ việc làm đủ những bước đó.

## 5. Tính công suất khả dụng theo người và theo tuần

Nên dùng **giờ/người/tuần** làm đơn vị cơ sở vì lịch đóng sổ, kiểm kê, nghỉ phép và cao điểm UAT thay đổi theo tuần. Với mỗi người \(i\) ở tuần \(w\):

\[
C_{i,w}=H_{i,w}-B_{i,w}-O_{i,w}-R_{i,w}
\]

Trong đó:

- \(H\): giờ làm việc theo lịch **sau khi trừ nghỉ phép, ngày nghỉ hoặc vắng mặt đã biết**; mọi yêu cầu làm ngoài giờ phải được phê duyệt và hạch toán riêng.
- \(B\): giờ BAU mà nhân sự **vẫn phải tự thực hiện** trong tuần.
- \(O\): giờ của **các nhiệm vụ khác** không thuộc BAU và không thuộc dự án ERP đang tính.
- \(R\): quỹ dự phòng cho gián đoạn/sự cố chưa đưa vào các khoản trên, với giả định minh bạch; không trừ trùng những giờ đã nằm trong \(B\) hoặc \(O\).
- \(C\): công suất có thể cam kết cho ERP; nếu kết quả âm thì kế hoạch hiện tại đã quá tải và cần điều chỉnh.

Với nhu cầu ERP được giao là \(D_{i,w}\), chênh lệch nguồn lực:

\[
G_{i,w}=\max(0,\ D_{i,w}-C_{i,w})
\]

Nếu \(G>0\), người đó **thiếu \(G\) giờ trong tuần**; không nên tự mặc định phần thiếu sẽ được bù bằng làm ngoài giờ. Khi có yêu cầu chuyên môn không thể giao người khác, tổng số giờ dư của bộ phận khác cũng không giải quyết được thiếu hụt ấy.

### Ví dụ tính công suất và xử lý thiếu hụt

Giả định một key user kho có lịch 40 giờ trong tuần UAT:

| Thành phần | Giờ/tuần |
|---|---:|
| Giờ làm việc theo lịch, không có ngày nghỉ | 40 |
| Công việc BAU kho đang phải làm | 28 |
| Cam kết khác (không tính trùng BAU) | 4 |
| Dự phòng sự cố phát sinh | 4 |
| **Công suất thực tế còn cho ERP \(C\)** | **4** |
| Nhu cầu ERP theo danh sách công việc \(D\) | **18** |
| **Thiếu hụt \(G\)** | **14** |

Viết tên nhân sự ấy vào kế hoạch với “45% thời gian cho ERP” vì 18/40 = 45% **không tạo thêm 14 giờ**. Để đạt 18 giờ ERP trong khuôn khổ tuần 40 giờ, quản lý có thể bố trí đồng nghiệp đủ năng lực nhận thay **14 giờ BAU**, đồng thời rà lại lịch 4 giờ cam kết khác và mức dự phòng. Nếu việc bàn giao BAU tốn 2 giờ của key user trong cùng tuần, 2 giờ đó cũng phải được tính vào năng lực cần giải phóng; cách khả thi hơn là hoàn tất bàn giao từ tuần trước.

Sau khi việc thay thế 14 giờ BAU có hiệu lực và không phát sinh gánh nặng khác trong tuần, công suất tính lại là:

\[
C'=40-(28-14)-4-4=18\ \text{giờ}
\]

Kết quả \(C'=D\) cho biết lịch **vừa đủ trên giấy**. Quản lý vẫn cần kiểm tra người thay có đủ năng lực, hệ thống quyền, thời gian và quy trình bàn giao; theo dõi mức sử dụng thực tế để phát hiện nếu giả định thay đổi.

### Các quy tắc tránh lập kế hoạch sai

- **Không tính trùng thời gian:** một phiên UAT chung 2 giờ có ba người tham gia tạo ra **6 giờ công** cho ba người, nhưng chỉ chiếm **2 giờ thời gian lịch** của từng người.
- **Không nhân đôi nguồn lực kiêm nhiệm:** một người là chủ quy trình và key user vẫn chỉ có một quỹ giờ.
- **Không dùng công suất trung bình che cao điểm:** trung bình tháng 12 giờ/tuần không có nghĩa tuần cutover cần 28 giờ đã được bảo đảm.
- **Không xem tất cả giờ là hoán đổi được:** quyết định phê duyệt của trưởng bộ phận không thể thay bằng thời gian rảnh của một nhân viên khác nếu chưa được ủy quyền phù hợp.
- **Không bỏ qua lịch doanh nghiệp:** khóa sổ cuối tháng, đợt kiểm kê, mùa bán hàng cao điểm, ngày nghỉ và giai đoạn kiểm toán có thể làm giảm mạnh công suất.
- **Không đưa gián đoạn vào hai nơi:** nếu đã giảm \(H\) theo ngày nghỉ thì không tiếp tục cộng cùng kỳ nghỉ vào \(R\).

## 6. Lập đường cong nhu cầu nguồn lực theo giai đoạn

Mức tham gia của người nghiệp vụ **thay đổi mạnh** qua các giai đoạn ERP. Lịch nguồn lực phải phản ánh đặc điểm này từ đầu thay vì chỉ ghi một tỷ lệ cố định cho cả dự án.

Bảng sau minh họa **một key user kho** trong dự án giả định 18 tuần, với lịch 40 giờ/tuần và kế hoạch điều phối BAU tương ứng. Các tuần, giờ và công việc là dữ kiện giả định để học cách lập kế hoạch, không phải tiêu chuẩn mặc định.

| Tuần | Giai đoạn | Giờ ERP cần dành / tuần | Kết quả nghiệp vụ chủ yếu |
|---|---|---:|---|
| 1–3 | Khảo sát hiện trạng và phạm vi | 8 | Mô tả quy trình nhập/xuất/kiểm kê và điểm khó khăn |
| 4–8 | Thiết kế đích, fit-gap, rà cấu hình | 10 | Duyệt luồng kho, quy tắc xử lý ngoại lệ, dữ liệu chủ |
| 9–11 | Chuyển dữ liệu thử, SIT, chuẩn bị UAT | 14 | Đối soát tồn, kiểm tra tích hợp và chuẩn bị kịch bản |
| 12–14 | UAT liên phòng ban | 20 | Chạy tình huống thực tế, ghi lỗi và kiểm thử lại |
| 15 | Cutover / go-live | 28 | Đếm và chốt tồn, xác nhận giao dịch mở, kiểm tra sau chuyển đổi |
| 16–18 | Hypercare và bàn giao vận hành | 12 | Xử lý sự cố, theo dõi giao dịch, hướng dẫn người dùng |

**Tổng giờ ERP dự kiến của key user kho trong ví dụ:**

\[
3\times8+5\times10+3\times14+3\times20+1\times28+3\times12
=240\ \text{giờ}
\]

Kết quả 240 giờ là **tổng công sức của một người trong 18 tuần**, không phải 240 giờ lịch cần xếp liên tục, và không gồm giờ của các đại diện mua hàng, kế toán, bán hàng, IT hay đối tác. Với chuẩn giả định 40 giờ/tuần, con số này tương đương **6 FTE-tuần công sức**, nhưng việc thực hiện vẫn phân tán trên 18 tuần và có những tuần cần giải phóng nhiều hơn.

Giả sử công suất ERP tự nhiên của key user chỉ là 4 giờ/tuần như ví dụ ở mục 5, mỗi giai đoạn cần được phê duyệt khả năng thay BAU hoặc điều chỉnh công việc tương ứng với số giờ còn thiếu: 4, 6, 10, 16, 24 và 8 giờ/tuần. Việc giải phóng đến 24 giờ BAU trong tuần cutover cần chuẩn bị trước, xem xét cắt giảm nhiệm vụ không thiết yếu và phân công người thay có đủ quyền.

### Ma trận phụ thuộc liên phòng ban

Không thể chỉ khóa lịch một đại diện kho trong khi các bên xác nhận giao dịch không tham gia. Một lịch tích hợp tối thiểu cần phản ánh:

| Buổi/đầu việc | Người cần tham gia | Kết quả cần thu |
|---|---|---|
| Chốt quy tắc mua và nhận hàng | Chủ quy trình mua hàng, trưởng kho, kế toán phải trả | Quy tắc và người phê duyệt tình huống thiếu/thừa hàng |
| Duyệt phân quyền | Chủ quy trình, IT/bảo mật, người kiểm soát nội bộ nếu áp dụng | Quyền tạo/duyệt/hủy giao dịch, phân tách nhiệm vụ |
| Đối soát chuyển dữ liệu tồn và công nợ | Chủ dữ liệu kho, kế toán, đội chuyển đổi dữ liệu | Bảng đối chiếu theo mã, đơn vị tính, kho và số dư |
| UAT mua hàng → nhận kho → hóa đơn | Key user mua hàng, kho, kế toán; IT/đối tác hỗ trợ | Kịch bản đạt, bằng chứng và danh sách lỗi |
| Diễn tập cutover | Các chủ quy trình liên quan, đội dữ liệu, IT, vận hành | Dòng thời gian, điểm chốt và điều kiện go/no-go |

Mỗi hàng cần **một thời gian chung khả thi**, **người quyết định** và **người thay thế được ủy quyền**, nếu có. Một người tham gia đúng vai trò nhưng vắng ở thời điểm phụ thuộc vẫn có thể chặn cả chuỗi.

## 7. Phương pháp phân bổ thời gian khả thi

### Bước 1: Tách nhu cầu theo công việc và mốc phụ thuộc

Lập danh sách đầu ra của từng nhóm: lựa chọn giải pháp, khảo sát/fit-gap, cấu hình và tích hợp, phân quyền, di chuyển và đối soát dữ liệu, SIT, UAT, cutover, hypercare. Với mỗi đầu ra, ước tính giờ người nghiệp vụ và **ngày cần kết luận**, không chỉ ngày bắt đầu.

Cần làm rõ cả số giờ trước buổi họp, sau buổi họp, thời gian phê duyệt và vòng kiểm thử lại. Những đầu việc chưa có dữ liệu ước tính có thể dùng khoảng thấp–cao và cập nhật sau phiên thử đầu tiên.

### Bước 2: Khảo sát công việc BAU và xung đột lịch của từng người

Làm việc với quản lý trực tiếp để lập công suất theo **từng tuần**; đánh dấu khóa sổ, cuối quý, kiểm kê, sản xuất cao điểm, kỳ nghỉ và các dự án song song. Phải hỏi người được giao nhiệm vụ và người quản lý BAU cùng lúc: “Những việc nào sẽ không còn do người này tự làm khi dành 18 giờ/tuần cho ERP?”.

### Bước 3: Chốt phương án giải phóng công suất

Xếp phương án theo ràng buộc thật:

- **Chuyển giao BAU có kiểm soát:** bố trí người thay và đào tạo trước; xác nhận quyền truy cập, năng lực xử lý và trách nhiệm xử lý lỗi.
- **Ưu tiên hoặc tạm dừng công việc ít cấp thiết:** được quản lý chức năng phê duyệt và đánh giá ảnh hưởng.
- **Bố trí SME phụ và người quyết định dự phòng:** phù hợp kỹ năng và có ủy quyền rõ; không để một người duy nhất giữ toàn bộ tri thức.
- **Thay đổi thứ tự hoạt động:** tránh khóa sổ, kiểm kê, chuyển lịch workshop hoặc chia nhỏ phiên kiểm thử nhưng vẫn giữ đủ kiểm thử liên phòng ban.
- **Điều chỉnh phạm vi/giai đoạn hoặc mốc bàn giao:** nếu thiếu nguồn lực có tính cấu trúc và không thể khắc phục kịp.

Việc thuê thêm đối tác hoặc điều thêm kỹ thuật viên **không tự giải phóng** thời gian của người cần phê duyệt nghiệp vụ. Chỉ chấp nhận tăng ca khi tuân thủ quy định, được duyệt và không tạo rủi ro sức khỏe hay chất lượng ra quyết định.

### Bước 4: Xác nhận cam kết bằng hai tuyến quản trị

**Quản lý chức năng** xác nhận người, số giờ, phương án bảo đảm BAU và quyền thay thế. **Quản lý dự án/chủ luồng công việc** xác nhận ngày, đầu việc, kết quả, công cụ và các phụ thuộc. **Chủ quy trình** xác nhận các quyết định mà mình hoặc người được ủy quyền phải ký.

Cam kết nên được lưu trong kế hoạch nguồn lực và được xem xét lại tại các mốc thiết kế, đóng băng phạm vi, bắt đầu UAT và trước cutover. Không chỉ sử dụng lời hứa “sẽ sắp xếp khi đến lúc”.

### Bước 5: Theo dõi hàng tuần, điều chỉnh trước khi trễ mốc

Trong cuộc họp điều phối ngắn theo tuần, đối chiếu:

- Giờ ERP **cần dùng tuần tới**, giờ **đã có cam kết** và giờ **thực tế sử dụng tuần trước**.
- Đầu ra đã hoàn tất, bị chặn hoặc chờ phê duyệt.
- Kịch bản UAT chưa chạy, lỗi cần kiểm thử lại và các phụ thuộc xuyên bộ phận.
- Người vắng mặt, BAU bất thường, chi phí và lịch người thay.
- Quyết định cần báo cáo Ban chỉ đạo nếu vượt thẩm quyền quản lý chức năng.

Không cần ép mọi người khai chi tiết từng phút; mục tiêu là nhìn ra **thiếu công suất và nguy cơ không đạt kết quả** để xử lý sớm.

## 8. Mẫu kế hoạch nguồn lực theo người–tuần

Một bảng có thể sử dụng trong kế hoạch dự án:

| Trường | Nội dung cần ghi |
|---|---|
| Tuần / giai đoạn / mốc | Ví dụ: tuần 12, bắt đầu UAT mua–kho–kế toán |
| Người và vai trò | Họ tên, bộ phận, key user / chủ quy trình / chủ dữ liệu |
| Đầu ra ERP được giao | Mã kịch bản, dữ liệu đối soát, quyết định gap, tài liệu đào tạo |
| Nhu cầu \(D\) | Giờ ERP ước tính của chính người đó |
| Giờ khả dụng \(H\) | Giờ theo lịch sau nghỉ vắng đã biết |
| BAU còn giữ \(B\), cam kết khác \(O\), dự phòng \(R\) | Phân tách để có thể rà soát giả định |
| Công suất \(C\) và thiếu hụt \(G\) | Tính theo công thức ở mục 5 |
| Người thay BAU / người ủy quyền | Họ tên, phạm vi, mức giờ, xác nhận của quản lý |
| Phiên làm việc cần tham gia | Ngày giờ cụ thể, đội cùng tham gia, đầu ra phải ký |
| Trạng thái và người duyệt | Dự kiến / đã chấp thuận / có rủi ro / cần quyết định |
| Công sức và kết quả thực tế | Giờ sử dụng, đầu ra hoàn thành, tồn đọng và ngày giải quyết |

Có thể vẽ **biểu đồ tải nguồn lực theo tuần** bằng cách so sánh \(D\) với \(C\) cho từng người. Các tuần có \(D>C\) cần hiện trong danh sách rủi ro. Đối với các công việc có phụ thuộc thời điểm, cần thêm lịch ngày/giờ cụ thể; biểu đồ giờ theo tuần không thể tự phát hiện mọi cuộc họp trùng nhau.

### Ví dụ điều phối ba người trong tuần UAT

Giả định cả ba có 40 giờ theo lịch, không nghỉ trong tuần; các thành phần giờ không trùng nhau:

| Nhân sự / vai trò | BAU \(B\) | Việc khác \(O\) | Dự phòng \(R\) | Công suất \(C\) | Nhu cầu UAT \(D\) | Thiếu \(G\) |
|---|---:|---:|---:|---:|---:|---:|
| Mai – key user kho | 30 | 4 | 2 | 4 | 12 | **8** |
| An – key user mua hàng | 24 | 4 | 4 | 8 | 10 | **2** |
| Linh – key user kế toán | 22 | 6 | 4 | 8 | 8 | **0** |
| **Tổng giờ** | **76** | **14** | **10** | **20** | **30** | **10** |

Tổng thiếu **10 giờ công** là thông tin hữu ích cho kế hoạch. Tuy nhiên, dự án **không nên chuyển 8 giờ công việc kiểm thử kho sang Linh** chỉ vì vai trò kế toán có vẻ không thiếu giờ: khả năng thực hiện còn tùy chuyên môn, quyền truy cập và tính độc lập của bước kiểm soát.

Phương án minh họa: quản lý kho giải phóng 8 giờ BAU của Mai; quản lý mua hàng giải phóng 2 giờ BAU của An; Linh giữ nguyên. Sau khi người thay đã nhận việc và quản lý xác nhận, công suất mới lần lượt là 12, 10 và 8 giờ, đúng nhu cầu tương ứng. Đội dự án vẫn phải **đặt lịch chung** cho các kịch bản liên phòng ban.

## 9. Quản trị xung đột ưu tiên và thay đổi phân bổ

Khi BAU và ERP tranh cùng một người, cần có cơ chế giải quyết thay vì mặc định người dùng phải tự chịu:

1. **Phát hiện sớm:** người được giao hoặc quản lý trực tiếp thông báo thời gian không đáp ứng ngay khi biết, kèm tuần, số giờ thiếu và đầu việc bị ảnh hưởng.
2. **Đánh giá tác động:** quản lý dự án xác định tiến độ, phụ thuộc, chi phí, dữ liệu, kiểm thử và quyết định nào bị chặn.
3. **Đề xuất phương án:** đổi lịch, thay BAU, giao SME có năng lực, ủy quyền quyết định, thu hẹp phạm vi hoặc thay mốc.
4. **Phê duyệt theo thẩm quyền:** quản lý chức năng duyệt nhân sự và BAU; chủ quy trình duyệt nội dung nghiệp vụ; Ban chỉ đạo xử lý thay đổi lớn về mốc, ngân sách hoặc mức rủi ro chấp nhận.
5. **Cập nhật kế hoạch gốc và thông báo:** thay số giờ, tên người, lịch hẹn, đầu ra và rủi ro; xác nhận lại với những bộ phận phụ thuộc.
6. **Kiểm tra hiệu quả:** tuần tiếp theo xem công suất được giải phóng có thật sự sử dụng được và đầu ra có đạt hay không.

Ví dụ, trưởng kho báo tuần 15 phải kiểm kê đột xuất, không thể dành 28 giờ cho cutover. Đây không đơn thuần là “trễ buổi họp”. Dự án phải xem xét việc chốt dữ liệu tồn, kiểm thử sau chuyển đổi và điều kiện go/no-go; nếu không tìm được phương án bảo đảm nghiệp vụ, cần trình cấp có thẩm quyền xem xét thay đổi lịch chuyển đổi.

### Dấu hiệu cần báo cáo lên Ban chỉ đạo

- Một vai trò thiết yếu thiếu công suất qua nhiều tuần dù đã thay lịch.
- Key user hoặc chủ quy trình liên tiếp vắng ở những phiên cần quyết định.
- Công việc làm sạch/đối soát dữ liệu không kịp mốc chuyển đổi.
- UAT có số lượng kịch bản tồn đọng lớn, lỗi nghiêm trọng chưa được kiểm thử lại hoặc người nghiệp vụ chưa thể ký xác nhận.
- Kế hoạch giải phóng BAU chưa có người thay đủ năng lực, quyền và trách nhiệm.
- Lịch mới làm ảnh hưởng mốc go-live, phạm vi hoặc ngân sách đã duyệt.

Cần nêu **vấn đề, số giờ/đầu ra thiếu, ảnh hưởng, phương án lựa chọn, người quyết định và hạn ra quyết định**. Chỉ báo “key user quá bận” không đủ để xử lý.

## 10. Bảo vệ thời gian ở bốn điểm rủi ro cao

### 10.1. Khảo sát và fit-gap

Nếu người nghiệp vụ không có thời gian chuẩn bị dữ liệu và xem xét quy trình hiện tại, nhóm triển khai sẽ thiết kế dựa vào giả định. Nên đặt sớm lịch phỏng vấn, phản biện sơ đồ TO-BE và phiên ra quyết định về gap. Mỗi gap cần người quyết định, thời hạn và cách lưu kết quả.

### 10.2. Di chuyển và đối soát dữ liệu

Nhân sự nghiệp vụ phải tham gia cả **chuẩn hóa trước chuyển**, **diễn tập đối soát** và **xác nhận sau chuyển**. Không nên xếp toàn bộ đối soát vào một ngày sát go-live; phát hiện mã hàng sai hoặc số dư thiếu có thể đòi hỏi kiểm tra dữ liệu nguồn, sửa ánh xạ và chạy chuyển lại.

### 10.3. SIT, UAT và kiểm thử lại

Phần lớn các phiên chạy thử đầu–cuối cần sự có mặt của **nhiều vai trò đồng thời**. Công suất phải tính giờ chuẩn bị, thực thi, lưu bằng chứng, trao đổi lỗi và chạy lại sau sửa. Đặc biệt, người có thẩm quyền ký UAT phải được phân bổ thời gian **xem kết quả và chấp nhận phần tồn đọng** trước ngày quyết định.

### 10.4. Cutover và hypercare

Lịch cutover phải nêu thời điểm chốt dữ liệu, đóng/mở giao dịch, kiểm đếm, rà đơn mở, kiểm tra tích hợp và xác nhận số dư. Đội nghiệp vụ cần có ca trực phù hợp nếu chuyển đổi ngoài giờ; tính đủ quy định về nghỉ bù, sự sẵn sàng của người hỗ trợ và phương án quay lui.

Sau go-live, thời gian hypercare dùng để nhận diện lỗi thực tế, đối chiếu giao dịch phát sinh, hướng dẫn người dùng và chuyển trách nhiệm sang đội vận hành. **Không được coi go-live là thời điểm giải phóng toàn bộ key user ngay lập tức.**

## 11. Đo lường và kiểm soát chất lượng phân bổ

Một số chỉ báo đơn giản, nên theo dõi cùng nhau:

| Chỉ báo | Cách đọc | Phản ứng phù hợp |
|---|---|---|
| **Khoảng thiếu công suất** \(\sum G\) theo người và tuần | Số giờ không được bảo đảm trong lịch đã lập | Giải phóng BAU, điều chỉnh phân công hoặc mốc |
| **Tỷ lệ giờ cam kết trên nhu cầu** | Tổng giờ đã được xác nhận / tổng giờ cần theo cùng phạm vi và kỳ đo | Chỉ dùng để phát hiện rủi ro, kiểm tra thêm từng vai trò trọng yếu |
| **Tỷ lệ hoàn thành đầu ra đúng hạn** | Số đầu ra được chấp nhận đúng hạn / số đầu ra đến hạn | Rà chất lượng, phụ thuộc và quyết định đang chờ |
| **UAT còn tồn** | Kịch bản chưa chạy, chưa có bằng chứng, chưa đạt và lỗi chưa kiểm thử lại | Thêm đúng vai trò và thời gian cần thiết; điều chỉnh thời hạn |
| **Thời gian chờ quyết định** | Số ngày một vấn đề nghiệp vụ chờ người có thẩm quyền kết luận | Đặt phiên quyết định, ủy quyền hợp lệ hoặc báo cấp trên |
| **Chênh lệch công sức kế hoạch–thực tế** | Giờ thực hiện so với ước tính, có giải thích nguyên nhân | Cập nhật giả định cho các tuần kế tiếp |

Chỉ báo giờ **không thay thế tiêu chí nghiệm thu**: người dùng có thể dùng đủ 20 giờ mà UAT vẫn chưa đạt. Do đó, khi một chỉ báo “đủ giờ” nhưng chất lượng đầu ra kém, phải xem lại kịch bản, dữ liệu, hướng dẫn, độ sẵn sàng hệ thống hoặc kỹ năng thực hiện.

## 12. Bài tập tình huống: quyết định lịch UAT

**Đề bài.** Một dự án ERP chuẩn bị UAT quy trình mua hàng → kho → kế toán trong tuần tới. Mỗi người có lịch làm việc 40 giờ, không nghỉ phép. Các giờ sau đây độc lập, không trùng nhau:

| Người | Giờ BAU | Cam kết khác | Dự phòng | Nhu cầu UAT |
|---|---:|---:|---:|---:|
| Hòa – mua hàng | 26 | 4 | 2 | 12 |
| Vy – kho | 30 | 2 | 2 | 14 |
| Khang – kế toán | 24 | 6 | 2 | 10 |

Hãy xác định **công suất ERP**, **giờ thiếu** của từng người và đề xuất phương án nguồn lực khả thi mà không giả định ai sẽ làm thêm giờ. Sau đó nêu **ba thông tin tối thiểu** cần xác nhận trước khi khóa lịch UAT chung.

### Tự đối chiếu

Theo \(C=H-B-O-R\) và \(G=\max(0,D-C)\):

| Người | Công suất \(C\) | Nhu cầu \(D\) | Giờ thiếu \(G\) |
|---|---:|---:|---:|
| Hòa | \(40-26-4-2=8\) | 12 | **4** |
| Vy | \(40-30-2-2=6\) | 14 | **8** |
| Khang | \(40-24-6-2=8\) | 10 | **2** |
| **Tổng** | **22** | **36** | **14** |

Có thể kiến nghị quản lý mua hàng, kho và kế toán sắp xếp người thay **lần lượt 4, 8 và 2 giờ BAU**, hoặc đề xuất một tổ hợp thay người có chuyên môn, điều chỉnh tuần và phạm vi UAT được phê duyệt. Nếu sắp xếp đủ giờ, công suất của Hòa, Vy và Khang đạt 12, 14 và 10 giờ. Cần kiểm tra người nhận BAU đủ khả năng thực hiện và không tạo thiếu hụt mới ở vị trí khác.

Ba xác nhận tối thiểu trước khi khóa lịch:

1. **Cam kết nguồn lực bằng tên người và giờ cụ thể** từ quản lý chức năng, kèm người nhận BAU và việc bàn giao.
2. **Lịch chung khả thi cho cả ba**, cùng môi trường, dữ liệu, quyền sử dụng và đầu mối hỗ trợ kỹ thuật đã sẵn sàng.
3. **Đầu ra và người nghiệm thu rõ ràng:** bộ kịch bản, cách lưu bằng chứng, xử lý lỗi, kiểm thử lại và người ký kết quả UAT.

Nếu không đạt điều kiện trên, cần điều chỉnh kế hoạch và báo rủi ro theo cơ chế quản trị dự án trước khi tuyên bố UAT đã sẵn sàng.

## 13. Câu hỏi kiểm tra trước khi phê duyệt kế hoạch nguồn lực

Một kế hoạch phân bổ người dùng nghiệp vụ nên trả lời được:

- **Đủ người:** ai sở hữu quy trình, ai làm việc chi tiết, ai đối soát dữ liệu, ai ký quyết định?
- **Đủ giờ:** nhu cầu mỗi tuần đã gồm chuẩn bị, làm việc, ghi nhận lỗi, kiểm thử lại và quyết định chưa?
- **Đủ công suất:** sau BAU, lịch khác, nghỉ phép và dự phòng, mỗi người còn bao nhiêu giờ thực tế?
- **Đủ phối hợp:** các buổi cần nhiều phòng ban có lịch chung, dữ liệu và điều kiện thực hiện không?
- **Đủ bảo đảm BAU:** ai làm việc thường nhật khi key user tham gia ERP; người thay đã được đào tạo và ủy quyền chưa?
- **Đủ phương án khi thay đổi:** nếu nhân sự vắng hoặc BAU đột xuất, ai xử lý, ai phê duyệt điều chỉnh và mốc nào bị ảnh hưởng?
- **Đủ bằng chứng:** tiến độ và nghiệm thu dựa trên đầu ra, thay vì chỉ dựa trên giờ đã tham dự?

## Ghi nhớ

**Phân bổ thời gian thực tế** là cam kết có thể thực thi của từng người theo từng tuần và đầu ra cụ thể. Trong dự án ERP, thời gian của người dùng nghiệp vụ là điều kiện để thiết kế đúng quy trình, chuẩn hóa và đối soát dữ liệu, kiểm tra tích hợp, UAT liên phòng ban, chuyển đổi an toàn và hỗ trợ sau go-live. Hãy luôn tính **nhu cầu công sức**, **công suất thực sự còn lại**, **thiếu hụt**, **cơ chế giải phóng BAU** và **người có thẩm quyền xác nhận**. Danh sách tham gia hoặc tỷ lệ FTE không đủ để chứng minh dự án đã có nguồn lực.
