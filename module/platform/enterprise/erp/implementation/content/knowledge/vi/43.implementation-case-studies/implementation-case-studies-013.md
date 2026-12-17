# Bảo vệ quyết định chuyển đổi từng đợt khi công ty thương mại và nhà máy có lịch khóa sổ khác nhau

## 1. Bối cảnh và mục tiêu tình huống

Một tập đoàn triển khai ERP cho hai pháp nhân có quan hệ mua bán nội bộ:

- **Công ty Thương mại (TM):** quản lý đơn hàng khách hàng, kho phân phối, giao hàng, hóa đơn bán và công nợ khách hàng.
- **Nhà máy (NM):** quản lý nguyên vật liệu, lệnh sản xuất, sản phẩm dở dang (WIP), chất lượng, kho thành phẩm, giá thành và giao hàng nội bộ cho TM.

Hai pháp nhân dùng chung một số danh mục và có giao dịch liên công ty, nhưng lịch khóa sổ khác nhau. TM chốt bán hàng, công nợ và tồn kho theo ngày cuối tháng. NM có lịch chốt sản xuất, kiểm kê, xác nhận WIP và tính giá thành kéo dài thêm vài ngày sau cuối tháng. Vì vậy, TM có thể sẵn sàng chuyển đổi trước NM.

Nếu chuyển cả hai quá sớm, NM có thể phải nạp số dư WIP, giá thành hoặc hàng nhận chưa hóa đơn (GR/IR) chưa được xác nhận. Nếu chờ cả hai, TM phải tiếp tục hệ thống cũ dù đã hoàn tất đối soát. Nếu chuyển theo đợt, trong một khoảng thời gian TM dùng ERP mới còn NM dùng hệ thống cũ; giao dịch liên công ty khi đó phải đi qua hai nền tảng.

Bài toán là bảo vệ quyết định chuyển đổi theo từng đợt bằng bằng chứng tài chính, dữ liệu, quy trình và khả năng vận hành. Cần xác định hệ thống nào là nguồn ghi nhận chính thức của từng pháp nhân trong từng khoảng thời gian, cách xử lý giao dịch liên công ty và cách đối soát để không bỏ sót hoặc ghi nhận trùng.

Các ngày, số lượng và mã giao dịch trong bài là **giả định minh họa**. Khi áp dụng thực tế, phải thay bằng lịch khóa sổ, lịch làm việc, hợp đồng, chính sách kế toán và dữ liệu được chủ sở hữu xác nhận.

## 2. Hồ sơ doanh nghiệp và lịch khóa sổ

### 2.1. Công ty Thương mại

TM hoạt động theo kỳ tháng dương lịch:

- Chốt giao dịch bán hàng và kho lúc 23:59 ngày cuối tháng.
- Ngày làm việc thứ nhất sau tháng: rà soát đơn chưa giao, giao một phần, hàng trả lại và hóa đơn.
- Ngày làm việc thứ hai: đối chiếu phải thu, phải trả, tồn kho và tài khoản kiểm soát.
- Cuối ngày làm việc thứ hai: trưởng tài chính ký số liệu tháng nếu không còn chênh lệch trọng yếu.

Sau khi ký số liệu, TM có thể chụp snapshot và chuẩn bị chuyển đổi. Giao dịch phát sinh trong tháng mới trước thời điểm freeze vẫn phải được ghi nhận trên hệ thống cũ và được chuyển sang ERP mới theo danh sách giao dịch phát sinh sau kỳ chốt. Không được bỏ qua các giao dịch đó chỉ vì số dư tháng trước đã ký.

### 2.2. Nhà máy

NM có lịch điều hành sản xuất và khóa sổ riêng:

- Chốt xác nhận sản xuất theo lịch nội bộ lúc hết ca ngày 25.
- Kiểm kê vật lý, xác nhận hàng cách ly và chênh lệch vào ngày 26.
- Đối chiếu tiêu hao nguyên vật liệu, sản lượng hoàn thành, phế phẩm, hàng chờ chất lượng và WIP trong các ngày tiếp theo.
- Hoàn tất tính giá thành, phân bổ chi phí và đối chiếu GR/IR đến ngày làm việc thứ tư sau cuối tháng.
- Giám đốc nhà máy và trưởng tài chính ký xác nhận kỳ vào cuối ngày làm việc thứ tư.

Mốc chốt xác nhận sản xuất ngày 25 không có nghĩa nhà máy ngừng mọi hoạt động. Các giao dịch kho, nhận nguyên vật liệu, xuất thành phẩm, điều chuyển và giao hàng vẫn có thể phát sinh đến cuối tháng và trong các ngày đầu tháng mới. Những giao dịch sau mốc 25 phải được phân loại đúng kỳ, có dấu vết và được đưa vào snapshot cuối cùng.

### 2.3. Quan hệ liên công ty

NM sản xuất thành phẩm và bán nội bộ cho TM. Hai bên có mã vật tư, đơn vị tính, quy cách đóng gói, mã khách hàng/nhà cung cấp liên công ty, đơn mua/bán nội bộ, giao hàng, nhận hàng, hóa đơn, giá chuyển giao, thuế, tài khoản phải thu/phải trả và hàng đang vận chuyển. Trong giai đoạn hai pháp nhân dùng hai hệ thống, mỗi giao dịch liên công ty phải có mã tham chiếu chung và trạng thái ở cả hai đầu.

## 3. Dữ kiện cutover minh họa

Giả định dự án chuẩn bị chuyển đổi sau kỳ tháng 9/2026. Lịch minh họa coi 01–02/10 và 05–06/10 là ngày làm việc:

| Mốc | Công ty Thương mại | Nhà máy |
|---|---|---|
| Chốt nghiệp vụ | 30/09/2026, 23:59 | Chốt xác nhận sản xuất 25/09; giao dịch kho tiếp tục đến 30/09 |
| Kiểm kê/xác nhận | Rà soát hàng tồn, hàng trả ngày 01/10 | Kiểm kê vật lý 26/09; xác nhận hàng cách ly và chênh lệch |
| Đối soát | AR/AP, tồn kho và tài khoản kiểm soát đến 02/10 | WIP, giá thành, GR/IR và tồn kho đến 06/10 |
| Ký số liệu | 02/10/2026 | 06/10/2026 |
| Ngày có thể cutover | 05/10/2026 | 07/10/2026 |

Ngày 30/09/2026 là thứ Tư; 01–02/10 là thứ Năm và thứ Sáu; 05–06/10 là thứ Hai và thứ Ba. Lịch thực tế phải được kiểm tra lại theo ngày nghỉ và lịch làm việc của doanh nghiệp.

Trong khoảng 05–06/10, TM dùng ERP mới còn NM tiếp tục ghi nhận trên hệ thống cũ. Dự báo trong hai ngày này có 8 đơn bán của TM cần thành phẩm từ NM, 6 chuyến giao nội bộ tổng cộng khoảng 1.200 đơn vị thành phẩm, 4 lần nhận hàng tại kho TM và một số hóa đơn nội bộ phát hành sau khi giao hàng. Có thể phát sinh thay đổi lịch giao, hàng thiếu hoặc hàng bị giữ chất lượng.

Đây là giai đoạn vận hành hỗn hợp. Không được để giao dịch liên công ty nằm ngoài sổ theo dõi hoặc được ghi nhận hai lần khi đồng bộ.

## 4. Ba phương án cần xem xét

**Phương án A – Chuyển đổi đồng thời ngày 01/10.**

Cả TM và NM cùng ngừng hệ thống cũ và mở ERP mới. Ưu điểm là không có giai đoạn hai pháp nhân vận hành trên hai hệ thống. Nhược điểm là NM chưa ký WIP, giá thành và GR/IR; dữ liệu có thể còn tạm tính hoặc thay đổi sau khi đã mở kỳ. Rủi ro gồm sai số dư đầu kỳ, sai giá trị tồn kho, bút toán điều chỉnh thiếu liên kết và khó phân biệt giao dịch trước/sau cutover.

**Phương án B – Chờ cả hai pháp nhân hoàn tất khóa sổ rồi chuyển đồng thời ngày 07/10.**

Hai bên cùng mở ERP mới sau khi NM ký số liệu. Phương án này giảm thời gian vận hành hỗn hợp nhưng TM phải tiếp tục dùng hệ thống cũ dù đã hoàn tất đối soát. Phạm vi cutover lớn hơn trong cùng cửa sổ, nhiều nhóm cùng tham gia và phải xử lý giao dịch phát sinh từ 01–06/10 ở cả hai pháp nhân.

**Phương án C – Chuyển theo đợt: TM ngày 05/10, NM ngày 07/10.**

TM chuyển sau khi đã ký số liệu; NM tiếp tục hệ thống cũ cho đến khi hoàn tất WIP, giá thành và GR/IR. Phương án chia nhỏ phạm vi mỗi đợt và tôn trọng lịch khóa sổ của từng pháp nhân, nhưng cần cơ chế vận hành hỗn hợp và kiểm soát giao dịch liên công ty.

| Tiêu chí | A: Đồng thời 01/10 | B: Đồng thời 07/10 | C: TM 05/10, NM 07/10 |
|---|---|---|---|
| Tôn trọng lịch khóa sổ | Không đạt với NM | Đạt | Đạt theo từng pháp nhân |
| Rủi ro WIP/giá thành | Cao nếu chưa ký | Thấp hơn | Thấp nếu NM giữ hệ thống cũ đến khi ký |
| Phạm vi cutover | Hai pháp nhân cùng lúc, NM chưa chốt | Hai pháp nhân cùng lúc | Chia theo hai đợt |
| Vận hành hai hệ thống | Ít sau go-live | Ít sau go-live | Có trong 05–06/10 |
| Giao dịch liên công ty | Tập trung tại thời điểm chuyển | Thấp hơn nếu hai bên cùng mở | Cần bridge và đối soát từng giao dịch |
| Khoanh vùng lỗi | Khó tách theo pháp nhân | Khó nếu nhiều lỗi cùng lúc | Có thể tách phạm vi từng đợt |
| Nhân lực | Đỉnh tải trong một cửa sổ | Đỉnh tải trong một cửa sổ | Phân bổ theo hai đợt |

### 4.1. Vì sao không chọn A trong tình huống này?

Nếu NM chưa ký WIP và giá thành, giá trị sản phẩm dở dang, thành phẩm và giá vốn có thể thay đổi sau khi ERP mở. Nạp số tạm tính rồi điều chỉnh sau làm tăng rủi ro sai giá trị tồn kho/giá vốn, bút toán điều chỉnh không liên kết với snapshot, chênh lệch giữa sổ phụ sản xuất và sổ cái, khó phân biệt giao dịch trước/sau cutover và phải mở lại kỳ ngoài quy trình.

Chỉ xem xét A nếu NM có cơ chế số liệu tạm được phê duyệt, chứng minh sai lệch cuối kỳ không trọng yếu và có quy trình điều chỉnh được kiểm soát. Dữ kiện hiện tại cho thấy NM cần đến 06/10 để ký, nên A không đáp ứng điều kiện đã thống nhất.

### 4.2. Khi nào B phù hợp?

B phù hợp nếu hai pháp nhân phụ thuộc vận hành quá chặt, không thể duy trì giao dịch qua hai hệ thống hoặc không đủ năng lực vận hành bridge liên công ty. Tuy nhiên, cần quản lý giao dịch phát sinh 01–06/10 trên hệ thống cũ, nạp chúng đúng cách và tránh tạo thêm một đợt đối soát lớn vào ngày chuyển.

Chờ cả hai không tự động đơn giản hơn. Một đợt lớn có thể làm tăng tải cho người dùng, dữ liệu, tích hợp, tài chính và hỗ trợ.

### 4.3. Khi nào C có thể được bảo vệ?

C phù hợp khi TM đã khóa sổ và ký số liệu; NM được phép tiếp tục hệ thống cũ đến hết 06/10; bridge liên công ty đã kiểm thử; mỗi giao dịch có mã tương quan duy nhất, chủ sở hữu hai đầu và trạng thái đối soát; danh mục dùng chung có chủ sở hữu; ban chỉ đạo chấp nhận giai đoạn hỗn hợp; và có tiêu chí dừng, phương án dự phòng cùng quyết định riêng cho từng đợt.

Do đó, C chỉ là **GO có điều kiện** cho Wave 1 khi bridge đạt kiểm thử. Wave 2 là quyết định độc lập sau khi NM hoàn tất khóa sổ và đạt cổng sẵn sàng. Wave 1 được GO không có nghĩa Wave 2 tự động được GO.

## 5. Xác định nguồn ghi nhận chính thức và ranh giới dữ liệu

### 5.1. Quy tắc system of record

Trong giai đoạn hỗn hợp, mỗi pháp nhân chỉ có một hệ thống ghi nhận chính thức cho giao dịch thuộc phạm vi của mình:

| Khoảng thời gian | TM | NM |
|---|---|---|
| Đến hết 04/10 | Hệ thống cũ; khóa theo runbook TM | Hệ thống cũ |
| 05–06/10 | ERP mới | Hệ thống cũ |
| Từ 07/10 sau khi Wave 2 GO | ERP mới | ERP mới |

Không cho phép cùng một pháp nhân ghi nhận chính thức trên cả hai hệ thống trong cùng khoảng thời gian, trừ quy trình dự phòng đã phê duyệt và có cơ chế đối chiếu. Bản sao dữ liệu, thông điệp tích hợp hoặc báo cáo từ hệ thống kia chỉ là dữ liệu trao đổi/tham chiếu, không phải sổ nghiệp vụ thứ hai.

Giao dịch liên công ty có hai bút toán ở hai pháp nhân là bình thường: mỗi bên ghi nhận phần nghĩa vụ của mình. Kiểm soát cần ngăn việc ghi trùng trong cùng một pháp nhân, đồng thời bảo đảm hai phía có cùng mã tham chiếu, số lượng, giá trị và thời điểm phù hợp.

### 5.2. Snapshot của TM

TM cần chốt thời điểm cuối cùng ghi nhận trên hệ thống cũ; đơn bán đã tạo/đã duyệt/giao một phần/chưa giao; đơn mua nội bộ đang mở với NM; tồn kho theo kho, vị trí, lô/serial và trạng thái chất lượng; công nợ khách hàng/nhà cung cấp; hàng đang vận chuyển; hàng nhận chưa hóa đơn; hóa đơn, trả hàng, điều chỉnh; và giao dịch phát sinh 01–04/10 trước khi freeze cutover.

Số dư tháng 9 đã ký không thay thế việc chuyển các giao dịch phát sinh tháng 10. Các giao dịch đó phải được chuyển như chứng từ mở hoặc giao dịch đã phát sinh, theo thiết kế và mã tham chiếu riêng.

### 5.3. Snapshot của NM

NM chỉ snapshot sau khi xác nhận sản lượng hoàn thành/dở dang/phế phẩm; WIP theo lệnh sản xuất, công đoạn, vật tư tiêu hao và chi phí phân bổ; nguyên vật liệu, bán thành phẩm, thành phẩm theo kho/vị trí/lô; hàng cách ly và chờ chất lượng; đơn mua nguyên vật liệu còn mở; hàng nhận chưa hóa đơn; đơn sản xuất mở, BOM, routing và phiên bản hiệu lực; giá thành, chênh lệch sản xuất; giao dịch liên công ty đang đi đường; công nợ nội bộ; và mọi giao dịch phát sinh sau mốc chốt sản xuất 25/09 đến thời điểm freeze NM.

Nếu WIP chưa thể xác định theo lệnh sản xuất hoặc chi phí chưa phân bổ, không dùng số ước lượng chưa được phê duyệt làm dữ liệu chính thức. Giữ NM trên hệ thống cũ đến khi đạt điều kiện hoặc xin quyết định thay đổi kế hoạch.

### 5.4. Giao dịch mở và delta

Phân loại giao dịch thành: đã hoàn tất trước snapshot và nằm trong số dư/sổ chi tiết; đã tạo nhưng chưa hoàn tất cần chuyển dưới dạng chứng từ mở; phát sinh sau kỳ chốt nhưng trước cutover cần nạp theo delta; đang vận chuyển hoặc chờ đối tác xác nhận; và bị hủy/đảo hợp lệ chỉ giữ để truy vết.

Mỗi giao dịch chỉ được đưa vào một đường xử lý. Nếu đã nằm trong snapshot, không nạp lại bằng delta. Nếu nạp delta, phải có danh sách khóa và báo cáo chống trùng. Không nạp số dư tổng cùng với khoản mở nếu khoản mở đã tạo số dư tài khoản kiểm soát.

## 6. Kiểm soát bridge liên công ty

### 6.1. Thành phần tối thiểu

Bridge trao đổi giao dịch giữa ERP TM và hệ thống cũ NM trong 05–06/10. Có thể tự động hoặc thủ công có kiểm soát, nhưng phải có mã giao dịch liên công ty duy nhất; mã chứng từ nguồn/đích; mã vật tư và bảng quy đổi được duyệt; đơn vị tính, số lượng, lô/serial, địa điểm giao nhận; giá chuyển giao, tiền tệ, thuế; thời điểm tạo/gửi/nhận/xác nhận; trạng thái xử lý, lỗi, retry, người chịu trách nhiệm; quy tắc chống gửi trùng và cách đối chiếu hai đầu.

Nếu bridge thủ công, dùng sổ điều phối có kiểm soát quyền, mã duy nhất và lịch đối chiếu. Email rời rạc không được là nguồn duy nhất xác định trạng thái giao dịch.

### 6.2. Ví dụ luồng đơn mua nội bộ

1. TM tạo đơn mua nội bộ trên ERP và cấp mã liên công ty, ví dụ IC-001.
2. Bridge chuyển thông tin sang hệ thống cũ của NM.
3. NM xác nhận đơn và lập kế hoạch giao trên hệ thống cũ.
4. NM xuất hàng, ghi nhận chứng từ giao và phát hành chứng từ liên quan theo quy trình.
5. Bridge gửi thông tin giao hàng về ERP TM.
6. TM nhận, kiểm đếm và ghi nhận nhập kho trên ERP.
7. Hai bên đối chiếu số lượng, ngày, giá và trạng thái hóa đơn.
8. Chỉ đóng giao dịch khi hai đầu khớp hoặc chênh lệch có quyết định xử lý.

TM chịu trách nhiệm cho đơn mua và nhận hàng của TM; NM chịu trách nhiệm cho đơn bán nội bộ, xuất hàng và ghi nhận sản xuất của NM. Người điều phối liên công ty theo dõi mã chung và xử lý trạng thái không khớp.

### 6.3. Chống gửi trùng và mất giao dịch

Mỗi thông điệp có ID duy nhất. Hệ thống nhận kiểm tra ID và khóa nghiệp vụ trước khi tạo chứng từ. Gửi lại cùng thông điệp không được tạo thêm chứng từ. Nếu phản hồi mất, tra cứu trạng thái đích trước khi gửi lại. Lỗi vào hàng đợi có mã nguyên nhân và chủ sở hữu. Sau xử lý thủ công, cập nhật trạng thái để tránh tự động chạy lại. Lưu nhật ký gửi, nhận, từ chối, retry và xác nhận.

Không nhập lại trực tiếp nếu chưa xác minh chứng từ đích đã tồn tại hay chưa.

### 6.4. Đối chiếu hàng đang vận chuyển

| Trường | Kiểm tra |
|---|---|
| Mã giao dịch | Liên kết chứng từ xuất NM và nhận TM |
| Mã hàng/đơn vị tính | Đúng mã và hệ số quy đổi |
| Số lượng xuất | Theo xác nhận kho NM |
| Số lượng nhận | Theo kiểm đếm kho TM |
| Số lượng đang đi đường | Xuất trừ nhận theo quy tắc hệ thống |
| Lô/serial/chất lượng | Truy vết đúng lô và tình trạng |
| Giá trị/tài khoản | Đối chiếu giá chuyển giao và tài khoản |
| Trạng thái | Đang giao, nhận đủ, nhận thiếu, hư hỏng hoặc tranh chấp |

Không cộng hàng đang đi đường vào tồn khả dụng tại cả hai kho. Nếu hàng đã xuất tại NM nhưng TM chưa nhận, theo dõi đúng trạng thái và tài khoản hàng đang vận chuyển theo chính sách kế toán.

### 6.5. Đối chiếu công nợ nội bộ

Đối chiếu đơn mua TM với đơn bán nội bộ NM; giao hàng NM với nhận hàng TM; hóa đơn NM với ghi nhận phải trả TM theo quy trình; giá, tiền tệ, thuế, điều khoản và ngày ghi nhận; cùng các chênh lệch có mã lý do, người xử lý và hạn. Số dư phải thu nội bộ và phải trả nội bộ phải đối chiếu được.

## 7. Danh mục dùng chung và thay đổi cấu hình

Mã vật tư, đơn vị tính, khách hàng/nhà cung cấp liên công ty, công ty, thuế, tiền tệ và tài khoản phải có chủ sở hữu. Trước Wave 1 cần chốt phiên bản danh mục, chỉ định nguồn chuẩn cho từng loại dữ liệu và duy trì bảng ánh xạ mã ERP với mã hệ thống cũ. Không tự tạo mã mới ở mỗi hệ thống hoặc suy luận mapping chỉ từ tên mô tả.

Trong 05–06/10, hạn chế thay đổi giá chuyển giao, thuế, đơn vị tính, phân bổ tồn, kho, chất lượng, tài khoản liên công ty, phê duyệt và giao diện. Thay đổi khẩn cấp cần phê duyệt, đánh giá ảnh hưởng cả hai hệ thống, kiểm thử và kế hoạch quay lui. Nếu không thể kiểm tra đồng thời hai đầu, hoãn thay đổi đến sau Wave 2.

## 8. Kế hoạch hai đợt

### 8.1. Chuẩn bị Wave 1

| Thời điểm | Hoạt động | Bằng chứng |
|---|---|---|
| Trước 30/09 | Chốt phạm vi TM, mapping, quyền và kịch bản | Baseline được duyệt |
| 30/09, 23:59 | Chốt giao dịch kỳ tháng TM | Snapshot và log cut-off |
| 01/10 | Kiểm tra đơn mở, giao một phần, trả hàng và tồn | Báo cáo ngoại lệ |
| 02/10 | Đối soát AR/AP, tồn kho, tài khoản kiểm soát; ký số liệu | Biên bản tài chính |
| 03–04/10 | Freeze, snapshot, nạp và đối chiếu TM | Migration log và reconciliation |

### 8.2. Cổng GO của TM – 05/10

Chỉ mở ERP TM khi số liệu tháng 9 đã ký; snapshot và giao dịch mở rõ ràng; đối soát số lượng, khóa, giá trị, AR/AP và tồn kho đạt; quyền production và quy trình bán/nhận hàng đã kiểm thử; bridge với hệ thống cũ NM đã chạy thử đầu-cuối; mã giao dịch liên công ty, chủ sở hữu hai đầu và báo cáo hàng đang vận chuyển sẵn sàng; quy tắc chống trùng/retry đã kiểm tra; và đội hỗ trợ có lịch trực trong giai đoạn hỗn hợp.

Nếu điều kiện chặn chưa đạt, TM chưa mở giao dịch mới trên ERP. Việc NM vẫn dùng hệ thống cũ không phải lý do để bỏ qua cổng GO của TM.

### 8.3. Vận hành hỗn hợp – 05 đến 06/10

Mỗi ngày kiểm tra ERP TM, hệ thống NM và bridge; đối chiếu đơn mua/đơn bán nội bộ; theo dõi giao hàng, nhận hàng và hàng đang vận chuyển; kiểm tra bản tin lỗi, retry và giao dịch chưa rõ trạng thái; đối chiếu số lượng, giá trị và công nợ liên công ty cuối ngày; chủ sở hữu hai pháp nhân ký xác nhận chênh lệch. Duy trì một báo cáo duy nhất có mã giao dịch, trạng thái hai đầu và người chịu trách nhiệm.

### 8.4. Cổng GO của NM – 07/10

Trước khi mở NM trên ERP, hoàn tất WIP, giá thành, GR/IR và tồn kho; giám đốc nhà máy và trưởng tài chính ký số liệu ngày 06/10; xác nhận giao dịch 01–06/10 trên hệ thống cũ; chụp snapshot sau freeze; đối chiếu nguyên vật liệu, WIP, thành phẩm, hàng cách ly và đơn sản xuất mở; kiểm tra giao dịch liên công ty đã hoàn tất/đang đi đường/chưa xuất; đối chiếu số dư nội bộ với TM; kiểm thử tích hợp ERP–ERP; xác nhận quyền, thiết bị xưởng, tác vụ và hỗ trợ.

Chỉ khi cổng GO của NM đạt mới chuyển nguồn ghi nhận chính thức của NM sang ERP. Sau thời điểm hiệu lực, không tiếp tục ghi giao dịch mới trên hệ thống cũ, trừ quy trình dự phòng đã kích hoạt.

## 9. Đối soát sau từng đợt và báo cáo hợp nhất

Mỗi pháp nhân có biên bản riêng về số lượng bản ghi nguồn/nạp/từ chối/bỏ qua; khóa nguồn/đích; số dư đầu kỳ và khoản mở; tồn kho theo vật tư, kho, vị trí, lô; WIP và giá trị sản xuất của NM; AR/AP và tài khoản liên công ty; danh sách chênh lệch, người xử lý và quyết định. Không lấy kết quả TM để suy ra NM đã đạt.

Bảng đối chiếu liên công ty minh họa:

| Mã | Chứng từ TM | Chứng từ NM | TM nhận | NM xuất | Kết luận |
|---|---|---|---:|---:|---|
| IC-001 | PO-T-001 / GR-T-001 | SO-N-001 / DO-N-001 | 200 | 200 | Khớp |
| IC-002 | PO-T-002 / GR-T-002 | SO-N-002 / DO-N-002 | 140 | 150 | Thiếu nhận 10 |
| IC-003 | PO-T-003 | SO-N-003 / DO-N-003 | 0 | 100 | Đang vận chuyển |

Bảng chỉ minh họa. Với IC-002, không tự sửa số lượng để làm khớp; điều tra thiếu hàng, giao nhiều đợt hoặc sai đơn vị. Với IC-003, xác nhận hàng đang đi đường và không ghi nhận như đã nhận đủ. Mỗi chênh lệch phải có người xử lý, hạn và cách đóng.

Báo cáo hợp nhất phải xác định nguồn chính thức của TM và NM theo ngày; giữ mã pháp nhân và kỳ kế toán; ánh xạ tài khoản theo phiên bản được duyệt; đối chiếu công nợ nội bộ theo giao dịch; loại trừ nội bộ khi hai phía đã xác nhận; theo dõi hàng đang vận chuyển và giao dịch chưa có đối ứng; không cộng cùng một giao dịch từ ERP và hệ thống cũ. Báo cáo tạm thời phải ghi rõ ngày chốt, nguồn và khoản chưa đối chiếu.

## 10. Cổng GO/NO-GO riêng cho từng wave

### 10.1. Wave 1 – TM

| Nhóm | Điều kiện |
|---|---|
| Tài chính | Kỳ tháng đã ký; AR/AP và tài khoản kiểm soát khớp |
| Dữ liệu | Đơn mở, tồn kho, khóa, số lượng và giá trị được đối soát |
| Nghiệp vụ | Đơn bán, giao hàng, nhận hàng và hóa đơn thử đạt |
| Tích hợp | Bridge có mã duy nhất, chống trùng và báo cáo trạng thái |
| Vận hành | Người dùng, kho, hỗ trợ và lịch trực sẵn sàng |
| Quản trị | Chủ sở hữu TM, NM và ban chỉ đạo chấp thuận giai đoạn hỗn hợp |

### 10.2. Wave 2 – NM

| Nhóm | Điều kiện |
|---|---|
| Tài chính/sản xuất | WIP, giá thành, GR/IR và số dư đã ký |
| Dữ liệu | BOM/routing, lệnh sản xuất mở, nguyên vật liệu và thành phẩm chính xác |
| Kho/chất lượng | Tồn theo kho/vị trí/lô và hàng cách ly được xác nhận |
| Liên công ty | Giao dịch 05–06/10 đã đối chiếu; không còn trạng thái không rõ |
| Tích hợp | Chuyển từ bridge ERP–legacy sang ERP–ERP đã kiểm thử |
| Vận hành | Thiết bị xưởng, quyền, tác vụ và hỗ trợ sẵn sàng |
| Quản trị | Giám đốc nhà máy, tài chính và ban chỉ đạo ký GO |

NO-GO nếu chưa có chữ ký khóa sổ; số dư, WIP hoặc tồn kho trọng yếu chưa đối soát; giao dịch liên công ty thiếu/trùng/không rõ trạng thái; bridge chưa chứng minh chống trùng và truy vết; mapping chưa được duyệt; không có người chịu trách nhiệm hàng đang vận chuyển; quyền production, tích hợp hoặc phục hồi chưa đạt; hoặc không đủ thời gian xác minh và quay lui.

Một lỗi ở NM không tự động buộc rollback TM nếu TM vẫn an toàn và bridge còn trong giới hạn. Nếu lỗi làm mất khả năng xác định nghĩa vụ liên công ty hoặc gây sai số liệu TM, phải dừng luồng liên quan và đánh giá lại Wave 1.

## 11. Hoãn Wave 2 hay rollback Wave 1?

Nếu NM chưa đạt GO ngày 07/10 nhưng TM vẫn ghi nhận đúng, giao dịch liên công ty đối soát được và bridge hoạt động an toàn, có thể **hoãn Wave 2**. NM tiếp tục hệ thống cũ; TM tiếp tục ERP. Ban chỉ đạo phê duyệt thời hạn mới, điều kiện mở lại và nguồn lực hỗ trợ.

Nếu bridge lỗi nhưng có thể tạm dừng giao dịch liên công ty mà không gây rủi ro dữ liệu, có thể dừng riêng luồng đó và dùng quy trình dự phòng đã duyệt.

Rollback Wave 1 chỉ xem xét khi ERP TM không thể duy trì giao dịch an toàn, dữ liệu sai/mất không thể khắc phục trong cửa sổ cho phép hoặc ranh giới hai hệ thống không còn kiểm soát được. Không rollback chỉ vì lịch Wave 2 bị lùi.

Runbook rollback phải quy định người có quyền quyết định; thời điểm dừng nhận giao dịch; cách chụp trạng thái ERP và hàng đợi; cách phân loại giao dịch đã hoàn tất/đang xử lý/chưa gửi; điểm phục hồi; cách khôi phục hệ thống nguồn; cách nhập bù sau snapshot và chống nhập trùng; cách đối chiếu số dư, tồn kho, giao dịch liên công ty; người xác nhận hệ thống nguồn hoạt động; và cách thông báo người dùng.

## 12. Rủi ro trọng yếu và kiểm soát

| Rủi ro | Hậu quả | Kiểm soát |
|---|---|---|
| NM chuyển trước khi WIP/giá thành ký | Sai số dư đầu kỳ, giá vốn và tồn kho | Giữ NM trên hệ thống cũ đến khi ký |
| Hai bên cùng sửa danh mục | Mapping lệch, sai vật tư/đơn vị | Một chủ sở hữu dữ liệu và quy tắc thay đổi |
| Giao dịch liên công ty gửi trùng | Nhân đôi đơn, giao hàng hoặc công nợ | ID duy nhất, chống trùng và tra cứu trước retry |
| Hàng đang vận chuyển không được theo dõi | Tồn kho sai ở hai đầu | Báo cáo in-transit theo chuyến |
| Hai hệ thống cùng được coi là sổ chính | Ghi nhận trùng hoặc thiếu | Quy định system of record theo pháp nhân/thời điểm |
| Chênh lệch kỳ kế toán | Ghi nhận sai cut-off | Timestamp, múi giờ, ngày nghiệp vụ và kỳ khóa |
| Báo cáo hợp nhất cộng trùng | Sai doanh thu, tồn kho hoặc công nợ | Nguồn dữ liệu theo pháp nhân và loại trừ nội bộ |
| Wave 2 bị trễ kéo dài | Chi phí bridge và hỗ trợ tăng | Hạn tối đa và tiêu chí thoát trạng thái hỗn hợp |
| Không rõ trách nhiệm | Giao dịch treo, chậm xử lý | RACI, lịch trực và sổ ngoại lệ |

Ban chỉ đạo phải xác định thời gian tối đa duy trì bridge, khối lượng giao dịch tối đa mỗi ngày, tỷ lệ giao dịch chưa đối soát cho phép, tần suất rà soát, người có quyền dừng và điều kiện chuyển sang phương án B. Không kéo dài trạng thái hỗn hợp vô thời hạn chỉ vì chưa chốt được ngày mới.

## 13. Bài tập tình huống

Dựa trên giả định trong bài:

1. Giải thích vì sao ngày 01/10 không phù hợp để chuyển đồng thời cả hai pháp nhân.
2. So sánh A, B và C theo rủi ro khóa sổ, độ phức tạp cutover và vận hành liên công ty.
3. Đề xuất điều kiện bắt buộc để TM được GO ngày 05/10.
4. Xác định dữ liệu/chứng từ phải đối chiếu trước khi NM được GO ngày 07/10.
5. Thiết kế cách xử lý đơn mua nội bộ tạo trên ERP TM trong khi NM vẫn dùng hệ thống cũ.
6. Đề xuất báo cáo hàng đang vận chuyển và công nợ liên công ty trong hai ngày hỗn hợp.
7. Nêu trường hợp có thể hoãn Wave 2 mà không rollback Wave 1.
8. Nêu điều kiện phải dừng luồng liên công ty hoặc rollback Wave 1.
9. Xác định cách lập báo cáo hợp nhất để tránh cộng trùng dữ liệu.
10. Soạn quyết định cho ban chỉ đạo, ghi rõ điều kiện, chủ sở hữu, thời hạn và tiêu chí dừng.

Khi làm bài, chỉ rõ mốc freeze, snapshot, chữ ký khóa sổ, thời điểm đổi system of record, cách xử lý giao dịch mở và người chịu trách nhiệm ở mỗi pháp nhân.

## 14. Gợi ý lời giải và quyết định mẫu

### 14.1. Phương án đề xuất

Với dữ kiện minh họa, chọn **Phương án C: TM chuyển ngày 05/10, NM chuyển ngày 07/10**, với điều kiện bridge liên công ty đã được kiểm thử và có khả năng đối soát đầy đủ.

Lý do:

- TM hoàn tất khóa sổ và ký số liệu ngày 02/10.
- NM cần đến ngày 06/10 để hoàn tất WIP, giá thành, GR/IR và ký số liệu.
- Chuyển đồng thời ngày 01/10 buộc NM dùng số liệu chưa hoàn tất.
- Chờ đến 07/10 để chuyển cả hai làm tăng phạm vi cutover cùng lúc, trong khi TM đã đủ điều kiện từ ngày 05/10.
- Hai ngày hỗn hợp có thể kiểm soát nếu mỗi giao dịch liên công ty có mã duy nhất, chủ sở hữu hai đầu, chống gửi trùng, đối soát hàng đang vận chuyển và quy tắc system of record.

Nếu bridge không đạt thử nghiệm, phương án C không được GO. Khi đó xem xét B hoặc lùi cả hai đợt; không mở TM rồi xử lý giao dịch liên công ty bằng email rời rạc.

### 14.2. Mẫu quyết định Wave 1

**Quyết định đề xuất:** GO có điều kiện cho TM từ 00:00 ngày 05/10/2026.

Điều kiện trước khi mở:

- Trưởng tài chính TM đã ký số liệu tháng 9 ngày 02/10.
- AR/AP, tồn kho, khoản mở và tài khoản kiểm soát đã đối chiếu.
- Snapshot và giao dịch phát sinh sau kỳ chốt có mã riêng.
- Bridge ERP TM – hệ thống cũ NM đã thử gửi, nhận, retry và chống trùng.
- Danh mục liên công ty, đơn vị tính và giá chuyển giao được phê duyệt.
- Chủ sở hữu giao dịch ở TM và NM đã được phân công.
- Báo cáo giao dịch liên công ty, hàng đang vận chuyển và hàng đợi lỗi sẵn sàng.
- Đội hỗ trợ có lịch trực từ 05 đến hết 07/10.

Điều kiện dừng: dừng nhận giao dịch liên công ty mới nếu bridge không xác định được trạng thái đích, phát sinh giao dịch trùng hoặc chênh lệch số lượng/giá trị trọng yếu không thể giải thích. Incident lead báo ban chỉ đạo và kích hoạt phương án dự phòng đã phê duyệt.

### 14.3. Mẫu quyết định Wave 2

**Quyết định đề xuất:** chỉ GO cho NM từ 00:00 ngày 07/10/2026 sau khi WIP, giá thành, GR/IR và tồn kho được xác nhận; giám đốc nhà máy và trưởng tài chính ký số liệu ngày 06/10; snapshot và danh sách giao dịch mở được khóa/đối soát; giao dịch liên công ty 05–06/10 khớp hoặc có ngoại lệ được phê duyệt; không còn trạng thái không rõ về hàng đang vận chuyển hoặc công nợ nội bộ; tích hợp ERP–ERP được kiểm thử; và quyền, thiết bị sản xuất, lịch tác vụ cùng đội hỗ trợ sẵn sàng.

Nếu chưa đạt, hoãn Wave 2; NM tiếp tục hệ thống cũ và TM tiếp tục ERP nếu kiểm soát liên công ty còn hiệu lực. Đặt thời hạn rà soát mới và giới hạn khối lượng giao dịch hỗn hợp.

## 15. Danh sách kiểm tra cho ban chỉ đạo

### Trước khi phê duyệt chiến lược theo đợt

- [ ] Lịch khóa sổ và người ký của từng pháp nhân đã xác nhận.
- [ ] Mốc chốt sản xuất, kiểm kê, WIP và tài chính được phân biệt.
- [ ] Phụ thuộc liên công ty và hệ thống dùng chung đã lập bản đồ.
- [ ] System of record theo pháp nhân và thời điểm đã quy định.
- [ ] Ranh giới dữ liệu và giao dịch mở của từng wave đã rõ.
- [ ] Bridge có chủ sở hữu, mã tương quan, chống trùng và đối soát.
- [ ] Phương án B nếu bridge không đạt đã được đánh giá.
- [ ] Tiêu chí GO/NO-GO, hoãn và rollback đã được duyệt.

### Trước Wave 1 – TM

- [ ] Khóa sổ TM đã ký.
- [ ] AR/AP, tồn kho và tài khoản kiểm soát đã đối chiếu.
- [ ] Snapshot, đơn mở và giao dịch phát sinh sau chốt được quản lý.
- [ ] Quyền production và quy trình bán/nhận hàng đạt.
- [ ] Bridge với NM đã kiểm thử đầu-cuối.
- [ ] Báo cáo hàng đang vận chuyển và giao dịch lỗi sẵn sàng.
- [ ] Người trực và chủ sở hữu hai đầu xác nhận.

### Trong giai đoạn hỗn hợp

- [ ] Mỗi giao dịch liên công ty có mã duy nhất.
- [ ] Đơn mua TM khớp đơn bán nội bộ NM.
- [ ] Xuất NM khớp nhận TM hoặc được ghi nhận đang đi đường.
- [ ] Bản tin gửi lại không tạo chứng từ trùng.
- [ ] Chênh lệch có người xử lý và hạn.
- [ ] Danh mục dùng chung không bị sửa đồng thời.
- [ ] Đối chiếu hai đầu được ký mỗi ngày.
- [ ] Báo cáo hợp nhất không cộng trùng hai hệ thống.

### Trước Wave 2 – NM

- [ ] WIP, giá thành, GR/IR và tồn kho đã ký.
- [ ] Đơn sản xuất, BOM/routing và dữ liệu mở đã đối chiếu.
- [ ] Hàng cách ly, lô/serial và hàng đang vận chuyển đã xác định.
- [ ] Công nợ liên công ty khớp với TM.
- [ ] Snapshot và migration log đạt.
- [ ] Tích hợp ERP–ERP và quyền production đã thử.
- [ ] Runbook dừng, hoãn và phục hồi sẵn sàng.

## 16. Kết luận

Khi công ty thương mại và nhà máy có lịch khóa sổ khác nhau, quyết định cutover phải dựa trên mức sẵn sàng của từng pháp nhân và các phụ thuộc liên công ty. Không thể dùng một ngày go-live chung nếu một bên chưa thể ký số liệu trọng yếu. Cũng không thể chuyển theo đợt mà thiếu quy tắc về nguồn ghi nhận chính thức, danh mục dùng chung, giao dịch liên công ty và đối soát hàng đang vận chuyển.

Trong tình huống minh họa, phương án TM ngày 05/10 và NM ngày 07/10 bảo vệ lịch khóa sổ riêng, chia nhỏ phạm vi cutover và cho phép kiểm chứng từng wave. Đổi lại, dự án phải chứng minh bridge vận hành an toàn trong hai ngày hỗn hợp. Nếu bridge không đạt, cần lùi hoặc chuyển sang phương án đồng thời sau khi cả hai bên sẵn sàng.

Một quyết định chuyển đổi tốt ghi rõ ngày freeze, snapshot, chữ ký khóa sổ, system of record, điều kiện GO/NO-GO, người chịu trách nhiệm, cách đối soát và tiêu chí dừng. Mỗi wave là một quyết định độc lập có bằng chứng; hoàn tất wave trước không thay thế việc xác nhận readiness của wave sau.

