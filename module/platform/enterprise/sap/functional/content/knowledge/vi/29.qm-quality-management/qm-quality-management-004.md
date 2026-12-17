# Chọn kế hoạch kiểm tra và cách lấy mẫu theo vật tư, nhà máy và thời điểm hiệu lực

> **Chương:** Quản lý chất lượng SAP QM  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về mua hàng, sản xuất, bán hàng, logistics, tài chính và kiểm soát chi phí; đối chiếu dữ liệu chủ, chứng từ và bút toán liên quan khi phát hiện sai lệch chất lượng.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt **kế hoạch kiểm tra** (*inspection plan*), **lô kiểm tra** (*inspection lot*), **đặc tính kiểm tra** (*inspection characteristic*) và **quy trình lấy mẫu** (*sampling procedure*).
2. Kiểm tra tính phù hợp của một inspection plan theo **vật tư (material)**, **nhà máy (plant)**, **ngày hiệu lực**, **số lượng lô** và các điều kiện lựa chọn đã cấu hình.
3. Xác định cách hệ thống lấy ra cỡ mẫu và quy tắc chấp nhận từ sampling procedure hoặc sampling scheme, thay vì tự chọn số mẫu theo cảm tính.
4. Kiểm chứng kết quả lựa chọn trên lô kiểm tra thực tế, truy ra nguyên nhân khi hệ thống chọn sai kế hoạch, không tính được mẫu hoặc chưa thể ghi nhận kết quả.
5. Đánh giá hệ quả nghiệp vụ từ kết quả kiểm tra sang xử lý tồn kho, mua hàng, sản xuất, logistics và các chứng từ liên quan trong SAP.

**Tình huống điển hình:** một vật tư được mua vào nhiều nhà máy, tiêu chuẩn kiểm tra thay đổi từ đầu tháng mới và quy định cỡ mẫu phụ thuộc kích thước lô. Nếu chỉ nhìn mã vật tư, người vận hành có thể gán nhầm một kế hoạch đã hết hiệu lực, áp dụng sai phương pháp lấy mẫu hoặc ra quyết định chất lượng trên dữ liệu không phù hợp.

SAP Quality Management (**SAP QM**) hỗ trợ các bước từ tạo lô kiểm tra, chọn thông số kiểm tra, lấy mẫu, ghi nhận kết quả cho đến quyết định sử dụng (*usage decision*). Các bước và giao diện phụ thuộc phiên bản SAP, nguồn phát sinh lô và cấu hình doanh nghiệp. Vì vậy, cần phân biệt **quy tắc chuẩn của nghiệp vụ** với **thiết lập cụ thể của hệ thống triển khai**.

## 2. Những đối tượng phải phân biệt trước khi chọn

| Đối tượng | Vai trò | Ví dụ và câu hỏi cần hỏi |
|---|---|---|
| **Material / Plant** | Phạm vi áp dụng nghiệp vụ chất lượng | Vật tư MAT-QM-410 tại nhà máy VN01 có cùng quy tắc với VN02 không? |
| **Inspection lot** | Đơn vị quản lý một lần kiểm tra, gắn với nghiệp vụ phát sinh và số lượng cụ thể | Lô kiểm tra được tạo cho 240 chiếc nhập mua; ngày nào được dùng làm *key date*? |
| **Inspection type / lot origin** | Điều khiển việc phát sinh lô và cách thực hiện kiểm tra theo quy trình | Lô phát sinh từ nhập hàng mua, sản xuất hay kiểm tra định kỳ? |
| **Inspection plan** | Task list mô tả các công đoạn và đặc tính cần kiểm tra | Kế hoạch nào hợp lệ cho vật tư, nhà máy, thời điểm và lượng lô này? |
| **Plan group / group counter** | Định danh nhóm và phương án (alternative) của task list | Có nhiều phương án cùng tên vật tư; phương án nào được phép chọn? |
| **Task list usage / status** | Phân loại mục đích sử dụng và tình trạng cho phép dùng kế hoạch | Plan đã được phát hành cho loại kiểm tra cần dùng chưa? |
| **Inspection characteristic** | Đại lượng hoặc tiêu chí cần kiểm tra, cùng giới hạn/yêu cầu đánh giá | Kiểm pH định lượng và lỗi ngoại quan định tính có quy tắc khác nhau không? |
| **Sampling procedure** | Phương pháp xác định cỡ mẫu và, tùy loại, quy tắc đánh giá mẫu | Lấy cố định 5 mẫu, tính theo tỷ lệ, dùng bảng mẫu hay kiểm 100%? |
| **Sampling scheme** | Bảng tra cỡ mẫu và ngưỡng chấp nhận, theo các tham số đã định nghĩa | Với lô 240 chiếc, mức kiểm tra và mức chất lượng đang áp dụng, lấy bao nhiêu? |
| **Dynamic modification** | Cơ chế điều chỉnh phạm vi/tần suất kiểm tra theo lịch sử chất lượng khi được cấu hình | Lô này có bị tăng, giảm mức kiểm tra hoặc được bỏ qua kiểm tra không? |

**Quan hệ cốt lõi:**

1. Nghiệp vụ nhập mua, sản xuất hoặc nghiệp vụ khác có thể tạo **inspection lot** theo thiết lập kiểm tra của material/plant.
2. Hệ thống xác định **inspection plan** thích hợp theo logic lựa chọn đã cấu hình cho lô đó.
3. Trong plan, mỗi công đoạn có thể chứa các **inspection characteristic**; từng đặc tính có thông số kiểm tra, quy tắc lấy mẫu và đánh giá tương ứng.
4. Hệ thống tính **sample size** cho đặc tính/lô (và có thể cho inspection point hoặc cấu trúc lấy mẫu cụ thể), sau đó người kiểm tra lấy mẫu, ghi kết quả và đánh giá.
5. **Usage decision** xử lý kết quả ở cấp lô theo quyền, mã quyết định và quy trình doanh nghiệp; không tự động suy ra rằng một kết quả đơn lẻ đã đủ để giải phóng toàn bộ tồn kho.

Kế hoạch kiểm tra là **dữ liệu chủ có hiệu lực theo thời gian**. Lô kiểm tra là **đối tượng giao dịch** đã được tạo và có thể giữ lại thông số được xác định ở thời điểm tạo/ấn định. Việc sửa plan sau đó không có nghĩa mọi lô đang mở sẽ tự cập nhật theo plan mới.

## 3. Các điều kiện lựa chọn inspection plan

### 3.1. Vật tư và nhà máy: điều kiện phạm vi đầu tiên

Một inspection plan có thể có **material assignment** cho một hoặc nhiều vật tư/nhà máy theo thiết kế SAP. Khi kiểm tra, cần đối chiếu **mã vật tư đầy đủ**, **plant của lô**, **đơn vị tính** và các assignment đang hiệu lực. Không suy rằng một plan dùng được ở nhà máy B chỉ vì cùng vật tư được kiểm tra thành công tại nhà máy A.

Ở dữ liệu chủ vật tư tại plant, phần thiết lập QM thường quyết định các loại kiểm tra được kích hoạt và các tham số liên quan. Phải kiểm tra điều kiện tạo lô trước khi điều tra lỗi chọn plan: **không phát sinh inspection lot** và **có lot nhưng chưa chọn được plan** là hai sự cố khác nhau.

Ví dụ, cùng vật tư MAT-QM-410 có thể được nhập tại VN01 để phân phối trực tiếp nhưng tại VN02 phải qua xử lý bổ sung. Hai plant có thể dùng kế hoạch, đặc tính, giới hạn, tần suất và cách lấy mẫu khác nhau theo yêu cầu chất lượng của từng cơ sở.

### 3.2. Ngày hiệu lực: xác định đúng key date

Inspection plan và nội dung task list có thông tin hiệu lực (ví dụ ngày *valid-from* và lịch sử thay đổi được kiểm soát). Khi có nhiều phiên bản thay đổi, cần xem **nội dung có hiệu lực tại key date của việc lựa chọn**, không chỉ xem bản mới nhất hiện trên màn hình.

Quy trình kiểm chứng ngày:

1. Ghi ngày chứng từ phát sinh nghiệp vụ, ngày tạo inspection lot, ngày kiểm tra dự kiến và **ngày thực sự được hệ thống dùng để chọn plan**.
2. Xác minh cách xác định key date trong luồng nghiệp vụ và cấu hình đang sử dụng; không tự giả định ngày hạch toán, ngày hiện tại và ngày lựa chọn luôn giống nhau.
3. Tại key date đó, đối chiếu thời gian hiệu lực của plan, các lần thay đổi có liên quan và tình trạng material assignment.
4. Nếu thay đổi plan đi kèm *change number* hoặc cơ chế quản lý thay đổi khác, kiểm tra đúng trạng thái/hiệu lực của thay đổi; không lấy bản tương lai áp dụng cho lô quá khứ.
5. Với lô tạo trước ngày đổi plan nhưng được xử lý sau, kiểm tra plan **đã thực sự được gán trên lô**; không kết luận chỉ từ ngày ghi kết quả kiểm tra.

**Ví dụ:** plan phiên bản mới có hiệu lực từ ngày **01/06/2026**. Lô có key date lựa chọn **31/05/2026** không tự chuyển sang phiên bản mới chỉ vì nhân viên bắt đầu ghi kết quả ngày **02/06/2026**. Nếu muốn đổi plan đã gán, phải dùng chức năng nghiệp vụ có thẩm quyền và kiểm tra ảnh hưởng đến dữ liệu kết quả đã ghi.

### 3.3. Lot size, usage, status và quy tắc chọn trong cấu hình

Ngoài material/plant/date, việc xác định plan có thể chịu ảnh hưởng của:

- **Khoảng số lượng lô** (lot-size range) được định nghĩa cho task list hoặc alternative.
- **Task list usage** được phép theo mục đích kiểm tra; mã usage là cấu hình trong hệ thống, không nên đoán từ tên plan.
- **Trạng thái của kế hoạch**: bản đang soạn, bị khóa hoặc chưa được phát hành có thể không được dùng để kiểm tra tùy thiết lập.
- **Selection ID và thứ tự ưu tiên/điều kiện lựa chọn** của inspection type, cùng các quy tắc chọn task list khác mà doanh nghiệp đã thiết lập.
- **Điều kiện nghiệp vụ bổ sung**, chẳng hạn đặc điểm quy trình, inspection specifications hoặc cơ chế gán thủ công nếu luồng đó được cho phép.

Nếu có **hai plan đồng thời thỏa** material, plant, ngày, lot size và trạng thái, không được tự mặc định rằng SAP luôn chọn bản mới nhất hoặc group counter lớn nhất. Cần xem **quy tắc chọn thực tế** và kết quả xác định trên inspection lot; trường hợp lựa chọn không đơn trị phải xử lý theo cấu hình/phân quyền nghiệp vụ.

## 4. Quy trình chọn kế hoạch kiểm tra có thể truy vết

### Bước 1 — Chốt dữ liệu của inspection lot

Thu thập ít nhất: mã inspection lot, vật tư, nhà máy, nguồn phát sinh/inspection type, số lượng kiểm tra, đơn vị tính, key date chọn plan, chứng từ nguồn và trạng thái lô. Ví dụ chứng từ nguồn là đơn mua và phiếu nhập hàng, lệnh sản xuất hoặc chứng từ chuyển kho tùy luồng.

Đối chiếu số lượng: **số lượng lô kiểm tra** không phải lúc nào cũng bằng số lượng trên đơn mua ban đầu. Có thể có nhập từng phần, quy đổi đơn vị, chia lô hoặc quy tắc tạo lot khác. Sử dụng đúng số lượng hệ thống dùng để xác định cỡ mẫu.

### Bước 2 — Lọc các plan ứng viên

Tại key date, chỉ xem các candidate đã khớp **material + plant + nguồn/usage cần thiết**, sau đó lọc theo **ngày hiệu lực**, **lot size** và **status**. Nếu không có candidate, xác định điều kiện loại bỏ trước khi sửa dữ liệu.

### Bước 3 — Xem logic lựa chọn và plan được gán

Đối chiếu **group**, **group counter**, version/hiệu lực, trạng thái và các operation/characteristic đã chuyển sang inspection lot. Nếu không khớp với dự kiến, truy selection ID, vật tư–nhà máy, khoảng lot size và thời điểm chọn. Một plan hiển thị hợp lệ ở ngày hôm nay không chứng minh rằng nó hợp lệ ở ngày tạo lô.

### Bước 4 — Kiểm tra sampling procedure tại từng đặc tính

Mở các inspection characteristic liên quan để xác định cách lấy mẫu được gán, tham số sampling procedure, sampling scheme nếu có và các điều kiện đánh giá. Phân biệt **đặc tính định lượng** (ghi số đo và giới hạn) với **đặc tính định tính/thuộc tính** (đếm lỗi, đánh giá chấp nhận). Không sử dụng một cỡ mẫu chung nếu kế hoạch thiết kế các đặc tính với cách lấy mẫu khác nhau.

### Bước 5 — Xác minh mẫu thực tế và xử lý nghiệp vụ

Kiểm tra **sample size đã tính trên inspection lot**, tình trạng mẫu/điểm kiểm tra, kết quả đã ghi, trạng thái đánh giá đặc tính và quyền đưa ra usage decision. Với kết quả không đạt, xem quy trình cách ly, thông báo chất lượng, kiểm tra bổ sung hoặc xử lý nhà cung cấp/sản xuất; không thay đổi thủ công sample size hay giới hạn chấp nhận để làm cho lô đạt.

## 5. Chọn và hiểu cách lấy mẫu

### 5.1. Các phương pháp thường gặp

| Phương pháp | Cách tính hoặc cách xác định | Tình huống phù hợp | Điều phải kiểm tra |
|---|---|---|---|
| **Fixed sample** | Cỡ mẫu cố định theo sampling procedure, ví dụ 5 mẫu | Kiểm tra một chỉ tiêu có yêu cầu cố định cho mỗi lô | Mẫu cố định có vượt số lượng lô không, có đúng đơn vị và điểm kiểm tra không? |
| **Percentage sample** | Lấy theo tỷ lệ của số lượng lô, ví dụ 10% của 240 chiếc = 24 chiếc trước các quy tắc làm tròn | Mức kiểm tăng theo kích thước lô | Quy tắc làm tròn, giới hạn tối thiểu/tối đa, đơn vị và cấu hình thực tế. |
| **Sampling scheme** | Tra bảng theo khoảng lot size cùng tham số chế độ kiểm tra, mức chất lượng và quy tắc đã cấu hình | Kiểm tra theo kế hoạch thống kê hoặc AQL được phê duyệt | Đúng bảng, phiên bản, inspection severity, AQL/chỉ tiêu và ngưỡng chấp nhận/từ chối. |
| **100% inspection** | Kiểm toàn bộ đơn vị phù hợp phạm vi đặc tính | Rủi ro cao hoặc yêu cầu kiểm tra toàn bộ | Khả năng thực thi, dữ liệu đo từng đơn vị và tác động kiểm tra phá hủy. |

**Không nhầm sampling procedure và sampling scheme:** procedure quy định phương pháp lấy mẫu/đánh giá được áp dụng cho đặc tính; scheme là bảng tham chiếu dùng khi phương pháp yêu cầu tra mẫu theo điều kiện thống kê. **Sample-drawing procedure**, nếu được doanh nghiệp dùng, giải thích cách tổ chức/lấy các mẫu vật lý và không mặc nhiên thay thế phương pháp tính sample size.

Một sampling scheme theo AQL cần có đầy đủ quy tắc của phương án lấy mẫu (ví dụ chuẩn tham chiếu, cấp kiểm tra, chế độ bình thường/tăng cường/giảm, bảng mã cỡ mẫu, tham số AQL và quy tắc quyết định). **Không thể suy duy nhất một cỡ mẫu chỉ từ AQL 1%** khi thiếu những tham số còn lại.

### 5.2. Chấp nhận mẫu khác với chấp nhận lô

Với kiểm tra theo **thuộc tính**, một kế hoạch mẫu đơn có thể xác định:

- **n**: số đơn vị được lấy để kiểm tra.
- **Ac** (*acceptance number*): số đơn vị lỗi/số lỗi tối đa mà phương án chấp nhận, theo đúng loại chỉ tiêu.
- **Re** (*rejection number*): ngưỡng mà kết quả mẫu dẫn đến không đạt phương án kiểm tra; với nhiều phương án mẫu đơn, Re = Ac + 1, nhưng phải dùng giá trị từ scheme đã phê duyệt.

Với kiểm tra **định lượng**, hệ thống có thể so sánh từng kết quả hoặc kết quả tổng hợp với giới hạn dưới/trên và các quy tắc đánh giá đã định nghĩa. Không áp nguyên tắc Ac/Re của thuộc tính lên các kết quả đo pH, độ dày, độ bền nếu kế hoạch không quy định như vậy.

Điểm cần phân biệt: một đặc tính **đạt theo quy tắc mẫu** không chứng minh mọi sản phẩm trong lô hoàn toàn không lỗi. Ngược lại, **một đặc tính không đạt** là cơ sở đánh giá/ngoại lệ theo quy tắc đã thiết lập, chưa tự động quyết định mọi thao tác hàng tồn và tài chính nếu chưa hoàn tất các bước có thẩm quyền.

### 5.3. Kiểm tra dynamic modification

Nếu có *dynamic modification rule* (DMR), lịch sử chất lượng có thể dẫn đến mức kiểm tra khác nhau, tăng/giảm phạm vi kiểm hoặc *skip* theo cấu hình. Cần:

1. Xem DMR có được áp dụng ở cấp lô hay đặc tính trong quy trình này không.
2. Kiểm tra chất lượng lịch sử, quality level và trạng thái hiện hành đã làm mức kiểm thay đổi như thế nào.
3. Đọc **cỡ mẫu hoặc quyết định skip thực tế** trên lô; không tính tay chỉ từ mẫu tiêu chuẩn rồi khẳng định hệ thống sai.
4. Không đổi quality level, ép skip hoặc dùng procedure khác để tránh kết quả kiểm tra bất lợi.

Các phép tính minh họa tiếp theo giả sử **không áp dụng DMR**, không có cơ chế skip và không có thay đổi mẫu do quy tắc đặc thù khác.

## 6. Ví dụ hoàn chỉnh: chọn plan theo vật tư, nhà máy và ngày

Các mã, lịch hiệu lực và bảng mẫu trong phần này **được xây dựng riêng để học**, không đại diện cho master data hay bảng thống kê chuẩn trên hệ thống SAP cụ thể.

**Dữ liệu lô cần kiểm tra:**

| Trường | Giá trị giả định |
|---|---|
| Vật tư | MAT-QM-410 |
| Nhà máy | VN01 |
| Nghiệp vụ | Nhập kho từ đơn mua; giả sử inspection type 01 được kích hoạt và quy trình cần inspection plan |
| Key date dùng để chọn plan | 12/05/2026 (đã xác nhận từ dữ liệu inspection lot của tình huống) |
| Số lượng cần kiểm tra | 240 chiếc |
| Task list usage cần dùng | Kiểm tra nhập hàng mua, theo mã usage được cấu hình của hệ thống học |
| Yêu cầu trạng thái | Plan đã được phát hành và đủ điều kiện lựa chọn |

### 6.1. Danh sách plan ứng viên

**Giả định:** các khoảng hiệu lực trong bảng biểu thị kết quả tra cứu lịch sử thay đổi/assignment, không khẳng định mọi khoảng là hai field lưu trực tiếp trên cùng màn hình SAP.

| Ứng viên (group/counter) | Material | Plant | Khoảng hiệu lực tại bước lựa chọn | Khoảng lot size | Usage / status | Đánh giá với lô trên |
|---|---|---|---|---|---|---|
| **P-410 / 01** | MAT-QM-410 | VN01 | 01/01/2026–31/05/2026 | 1–500 | Đúng usage, released | **Phù hợp** |
| P-410 / 02 | MAT-QM-410 | VN01 | Từ 01/06/2026 | 1–500 | Đúng usage, released | Chưa tới ngày hiệu lực |
| P-410 / 03 | MAT-QM-410 | VN01 | Từ 01/01/2026 | 501–2.000 | Đúng usage, released | Không đúng khoảng lot size |
| P-420 / 01 | MAT-QM-410 | VN02 | Từ 01/01/2026 | 1–500 | Đúng usage, released | Không đúng plant |
| P-430 / 01 | MAT-QM-410 | VN01 | Từ 01/01/2026 | 1–500 | Đúng usage, chưa phát hành | Không đủ status |

Theo **giả định các điều kiện của ví dụ đều được cấu hình như bảng**, plan hợp lệ là **P-410 / 01**. Kết luận chỉ có hiệu lực khi kết quả xác định plan trên inspection lot và selection ID nhất quán với giả định; không chỉ dựa vào bảng lọc tự lập.

Thử thay đổi một biến:

- Nếu key date đổi thành **02/06/2026** và số lượng vẫn 240, P-410 / 02 sẽ thay P-410 / 01 vì khoảng hiệu lực của bản cũ kết thúc ngày 31/05.
- Nếu giữ ngày **12/05/2026**, plant VN01 nhưng số lượng là **600 chiếc**, ứng viên theo ví dụ là P-410 / 03; phải kiểm tra cỡ mẫu của plan đó riêng.
- Nếu plant đổi thành **VN02** và số lượng 240, P-420 / 01 là ứng viên theo bảng; không sử dụng P-410 / 01 của VN01.
- Nếu plan phù hợp duy nhất chưa được phát hành hoặc assignment không hợp lệ thì **không tự lấy plan bất kỳ**. Cần sửa dữ liệu chủ hoặc xử lý lựa chọn có kiểm soát và được phép.

### 6.2. Đọc các đặc tính và quy tắc mẫu trong P-410 / 01

Trong tình huống này, plan có hai đặc tính cần kiểm:

| Công đoạn / đặc tính | Loại kiểm tra | Điều kiện đánh giá | Sampling procedure giả định |
|---|---|---|---|
| OP-001 / Ngoại quan vỏ bao | Thuộc tính; đếm số chiếc có lỗi theo định nghĩa đã phê duyệt | Dùng ngưỡng Ac/Re của phương án mẫu đơn | **SP-ATTR-01**, dùng sampling scheme **SC-ATTR-01** |
| OP-002 / Độ pH | Định lượng | Mỗi kết quả đo cần nằm trong khoảng **6,5–7,5** | **SP-PH-05**, cố định **5 mẫu** |

**Bảng tra SC-ATTR-01 giả định cho tình huống:** với lot size **201–500 chiếc**, chế độ kiểm tra **bình thường**, tham số chất lượng **AQL 1,0%**, bảng được quản trị của doanh nghiệp cho kết quả **n = 32 chiếc; Ac = 1; Re = 2**. Đây là giá trị tra cứu **được quy định sẵn cho bài học**, không phải kết quả suy trực tiếp từ AQL hoặc lời khẳng định về tiêu chuẩn ISO/ANSI cụ thể.

Với lô **240 chiếc**, kết quả mẫu cho hai đặc tính là:

| Đặc tính | Kích thước mẫu phải kiểm | Vì sao |
|---|---:|---|
| Ngoại quan | **32 chiếc** | Tra SC-ATTR-01 theo đúng bucket 201–500 và tham số đã nêu |
| pH | **5 mẫu** | SP-PH-05 sử dụng fixed sample |

Không mặc định rằng hai đặc tính cần **37 chiếc khác nhau**: cách lấy mẫu vật lý, khả năng dùng chung mẫu và yêu cầu phá hủy/không phá hủy phải tuân thủ hướng dẫn kiểm tra. Cỡ mẫu của mỗi đặc tính phải khớp với số hệ thống tính và số mẫu thực sự lấy.

### 6.3. Ghi nhận và đánh giá kết quả

Giả sử kỹ thuật viên thực hiện đúng số lượng mẫu và ghi:

- **Ngoại quan:** trong 32 chiếc được chọn, có **2 chiếc lỗi** theo tiêu chí đã định nghĩa. Vì **2 ≥ Re = 2**, đặc tính ngoại quan **không đạt** theo phương án mẫu của bài.
- **pH:** 5 kết quả là **6,8; 7,0; 7,2; 6,9; 7,1**. Mọi số đo nằm trong khoảng **6,5–7,5**, nên đặc tính pH **đạt** theo quy tắc từng phép đo của bài.

**Kết luận:** không thể tuyên bố toàn bộ inspection lot đạt chỉ vì pH đạt. Cần xử lý đặc tính ngoại quan không đạt theo quy trình của doanh nghiệp: kiểm tra dữ liệu, đánh giá nguyên nhân, xác định có cần kiểm bổ sung/rework/quality notification hay từ chối lô và ra **usage decision** bởi người có quyền. Quyền sử dụng tồn kho sau đó phụ thuộc kiểm soát chất lượng, quyết định sử dụng và các bước stock posting được cấu hình.

Nếu chỉ có **1 chiếc lỗi ngoại quan trên 32 mẫu**, đặc tính này thỏa **Ac = 1** theo bảng giả định. Điều đó cho phép đánh giá đặc tính theo quy tắc lấy mẫu, **không phải** bảo đảm tỷ lệ lỗi thực tế trong toàn bộ 240 chiếc bằng 1/32 hay bằng 0.

## 7. Mô hình quyết định khi hệ thống không chọn đúng plan

~~~mermaid
flowchart TD
    A[Nhận inspection lot và chứng từ nguồn] --> B{Lot có được tạo đúng không?}
    B -- Không --> C[Kiểm tra QM setup tại material plant và nghiệp vụ phát sinh]
    B -- Có --> D[Chốt material plant key date lot size inspection type]
    D --> E[Kiểm tra assignment, hiệu lực, lot size, usage, status]
    E --> F{Có plan ứng viên hợp lệ?}
    F -- Không --> G[Sửa nguyên nhân dữ liệu chủ theo quy trình]
    F -- Có --> H[Kiểm tra selection ID và plan thực tế gán trên lot]
    H --> I{Plan được gán phù hợp?}
    I -- Không --> J[Điều tra ưu tiên chọn hoặc gán lại theo quyền]
    I -- Có --> K[Kiểm tra đặc tính và sampling procedure]
    K --> L{Sample size và quy tắc đánh giá đúng?}
    L -- Không --> M[Kiểm tra scheme, DMR, lot size, đặc tính]
    L -- Có --> N[Ghi kết quả và xử lý quyết định sử dụng]
~~~

Mỗi lần phát hiện lệch, xác nhận nguyên nhân trên chính inspection lot liên quan trước khi thay đổi dữ liệu chủ. Điều này tránh sửa một plan đang dùng đúng cho các lô khác chỉ để giải quyết ngoại lệ riêng lẻ.

## 8. Kiểm tra trên SAP và đối chiếu giữa các phân hệ

### 8.1. Điểm kiểm tra SAP Functional

Tùy phiên bản, người học có thể tra cứu trên các ứng dụng quản lý inspection plan, hiển thị inspection lot, hiển thị master inspection characteristic và sampling procedure/scheme. Trong SAP GUI truyền thống, **QP03** thường dùng để hiển thị inspection plan, **QA03** để xem inspection lot. Tên ứng dụng Fiori, quyền truy cập và các bước chọn kế hoạch tùy phạm vi triển khai; không mặc định mọi tenant có cùng màn hình hay cùng trường dữ liệu.

Khi xác minh một lô thực tế, lưu lại:

1. **Material master tại plant:** inspection type đã kích hoạt, thiết lập inspection with task list/specification và thông tin QM liên quan; phân biệt lỗi không tạo lô với lỗi chọn kế hoạch.
2. **Dữ liệu inspection lot:** origin/type, material, plant, số lượng, ngày key date thực tế, trạng thái xác định kế hoạch, group/counter được gán, chứng từ nguồn.
3. **Inspection plan:** material assignment, usage, status, lot-size range, thời gian hiệu lực và lịch sử thay đổi, operations và inspection characteristics; kiểm tra điều kiện lựa chọn khi nhiều plan cùng ứng viên.
4. **Sampling master data:** phương pháp sample, sampling scheme, tham số severity/AQL nếu có, ngưỡng Ac/Re, DMR và điều kiện làm tròn hoặc sample-drawing.
5. **Kết quả trên lô:** cỡ mẫu được tính, số mẫu thực lấy, kết quả từng đặc tính, tình trạng đánh giá và usage decision. Nếu plan được thay đổi sau khi tạo lot, so sánh cả dữ liệu thực tế trên lot.

### 8.2. Ảnh hưởng đến nghiệp vụ liên quan

| Phân hệ/quy trình | Cần đối chiếu gì khi phát hiện sai lựa chọn plan hoặc mẫu? |
|---|---|
| **MM / Mua hàng** | Đơn mua, nhập hàng, số lượng lô và nhà cung cấp có đúng; hàng đang ở trạng thái kiểm tra hay khả dụng; có claim/return nhà cung cấp không? |
| **PP / Sản xuất** | Lệnh sản xuất, batch, lot xuất hiện ở công đoạn nào; kết quả có yêu cầu rework, scrap, cách ly thành phẩm hoặc cập nhật quy trình không? |
| **SD / Bán hàng** | Lô/chuyến hàng đã đủ điều kiện giao chưa; quyết định chất lượng có ảnh hưởng đến ngày cam kết hay điều kiện khách hàng không? |
| **Logistics / Kho** | Chuyển trạng thái tồn, kho lưu mẫu, cách ly, stock posting sau usage decision và tính truy vết batch/serial nếu áp dụng. |
| **FI/CO / Tài chính, chi phí** | Khi phát sinh chuyển kho, trả hàng, hủy hàng, scrap hoặc rework, đối chiếu chứng từ kho, chứng từ kế toán và chi phí thực tế theo cấu hình; không suy ra bút toán chỉ từ việc đặc tính không đạt. |

Để tránh chênh lệch giữa các phân hệ, không dùng sửa kết quả kiểm tra hoặc thay dữ liệu chủ một cách không truy vết nhằm khớp số lượng tồn. Trước tiên xác định **chứng từ nghiệp vụ nào đã phát sinh**, **trạng thái kiểm tra nào đang hiệu lực**, **ai đã quyết định sử dụng** và **chứng từ kế toán nào thực sự được tạo**.

## 9. Những sai lệch phổ biến và cách tìm nguyên nhân

| Biểu hiện | Nguyên nhân cần kiểm chứng | Hướng xử lý nghiệp vụ |
|---|---|---|
| Không có inspection lot sau nhập hàng | Chưa bật đúng inspection type, không đủ điều kiện phát sinh lot, lỗi tích hợp/chứng từ | Kiểm tra QM setup, chứng từ nhập và log phát sinh lô; xử lý theo quyền. |
| Có lot nhưng không tìm được plan | Thiếu assignment material–plant, plan ngoài ngày/lot size, sai usage, chưa released | Soát từng điều kiện; sửa kế hoạch/assignment theo hiệu lực thích hợp. |
| Hệ thống chọn plan cũ | Key date khác dự kiến, lot đã được gán trước khi đổi plan, lịch sử thay đổi chưa đúng | Đối chiếu ngày và plan được gán trên lot; xử lý việc chọn/gán lại theo quy trình. |
| Có nhiều plan đều có vẻ hợp lệ | Khoảng lot size/ngày chồng lấn; selection ID/ưu tiên không được hiểu đúng | Kiểm tra cấu hình chọn task list và tính duy nhất của ứng viên; sửa thiết kế nếu cần. |
| Cỡ mẫu không giống bảng tính tay | Sai số lượng lot/đơn vị, sai sampling scheme, rounding, severity, DMR hoặc skip | Đọc procedure thực tế trên đặc tính và kết quả tính mẫu ở lot. |
| Cỡ mẫu đúng nhưng kết luận đạt/sai bất thường | Sai limits, catalog/code, Ac/Re, cách quy định số đơn vị lỗi so với số lỗi | Soát định nghĩa đặc tính, đơn vị, kết quả gốc và cơ chế đánh giá. |
| Sau sửa plan, lot cũ vẫn giữ đặc tính trước đó | Lot đã được chọn/gán task list trước thay đổi | Xem cơ chế cập nhật/reassign có kiểm soát và tác động tới kết quả đã ghi. |
| QA đã đánh giá nhưng hàng chưa giao được | Usage decision, stock posting, quality stock, batch status hoặc quy trình kho chưa hoàn tất | Truy trạng thái tồn và chứng từ MM/warehouse liên quan. |

**Không được chữa lỗi chọn sai plan bằng cách** sửa ngày hạch toán không đúng nghiệp vụ, hạ ngưỡng chất lượng, đánh dấu released vô điều kiện, giảm sample size tùy ý hoặc bỏ qua kết quả không đạt. Những thay đổi đó có thể làm sai lịch sử chất lượng và ảnh hưởng đến giao hàng, truy xuất nguồn gốc, giá trị tồn kho.

## 10. Mẫu biên bản kiểm chứng và tiêu chí chấp nhận

Một biên bản ngắn nên có dạng:

~~~text
Nghiệp vụ:      GR từ PO; kiểm tra đầu vào
Inspection lot: <mã thực tế>
Material/Plant: MAT-QM-410 / VN01
Lot quantity:   240 chiếc
Key date:       12/05/2026; đã kiểm tra trên lot
Plan được gán:  P-410 / 01
Đối chiếu:      Material assignment PASS; Plant PASS
                Hiệu lực PASS; Lot size PASS
                Usage/status PASS; Selection rule PASS
Đặc tính 1:     Ngoại quan, scheme SC-ATTR-01
                n=32, Ac=1, Re=2; lỗi ghi nhận=2; NOT PASS
Đặc tính 2:     pH, fixed sample n=5; 5 kết quả trong 6,5-7,5; PASS
Kết luận:       Có đặc tính ngoại quan không đạt; chờ xử lý theo QM.
Chứng từ nguồn: <PO / GR / material document>
Người kiểm tra: <vai trò và thời điểm>
Hồ sơ:          <kết quả, ảnh/mẫu, phiên bản plan/scheme, quyết định>
~~~

**Điều kiện nghiệm thu một cấu hình lựa chọn plan và lấy mẫu:**

- Với **cùng material và cùng nghiệp vụ**, nhà máy khác nhau chỉ chọn các plan được assignment hợp lệ cho plant tương ứng.
- Trước/sau ngày hiệu lực, hệ thống chọn nội dung task list có hiệu lực tại **key date được xác nhận**, đồng thời giữ khả năng truy vết cho lot đã tạo.
- Với lot size nằm trong/ngoài từng khoảng, kết quả selection đúng thiết kế; không chọn ngẫu nhiên khi có plan cạnh tranh.
- Sampling procedure và sampling scheme gán đúng characteristic; sample size và ngưỡng đánh giá khớp với dữ liệu lot, thời điểm và DMR thực tế.
- Kết quả đạt/không đạt có thể tái tính theo quy tắc; usage decision và stock posting thực hiện đúng người, đúng bước, đối chiếu được chứng từ liên quan.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Vật tư MAT-QM-410, plant VN01, lot size 240 chiếc, key date 02/06/2026. Theo bảng ví dụ, ứng viên nào phù hợp?

**Câu 2.** Một đặc tính dùng fixed sample 5 mẫu, một đặc tính dùng scheme cho ra 32 chiếc. Có thể mặc định tổng cộng phải lấy 37 chiếc phân biệt không?

**Câu 3.** Theo ví dụ ngoại quan, trong 32 mẫu có 2 chiếc lỗi và scheme quy định Ac = 1, Re = 2. Đặc tính có đạt không? Có được tự động kết luận và xuất bán toàn bộ lô không?

**Câu 4.** Nhân viên sửa inspection plan ngày 05/06 nhưng một inspection lot đã được tạo và gán plan ngày 31/05. Vì sao lot có thể vẫn dùng đặc tính cũ?

**Tự đối chiếu:**

1. **P-410 / 02**, nếu mọi điều kiện lựa chọn khác trong ví dụ vẫn đúng; P-410 / 01 hết hiệu lực sau 31/05.
2. **Không.** Hai cỡ mẫu được tính theo đặc tính; cách lấy mẫu vật lý và việc dùng chung mẫu tùy quy trình được phê duyệt.
3. **Không đạt theo scheme giả định** vì 2 lỗi chạm ngưỡng Re. Việc xử lý lô, stock posting và giao hàng phải qua quy trình quyết định sử dụng tương ứng.
4. Vì dữ liệu kiểm tra đã gán vào **inspection lot** là dữ liệu giao dịch tại thời điểm lựa chọn. Việc thay đổi master plan sau đó không mặc nhiên cập nhật lot đang mở hoặc kết quả đã ghi.

**Ghi nhớ khi làm SAP Functional:** chọn kế hoạch kiểm tra phải dựa trên **material + plant + ngày hiệu lực + kích thước lô + usage/status + logic selection**; kiểm tra mẫu phải đi từ **đặc tính → sampling procedure → sampling scheme/điều kiện sửa mức kiểm → cỡ mẫu và quy tắc đánh giá trên inspection lot**. Kết quả chất lượng cần được đối chiếu tiếp với quyết định sử dụng, trạng thái kho và các chứng từ phát sinh thực tế.
