# Kiểm chứng phân rã, phân bổ, data action, phê duyệt và khóa kế hoạch theo khả năng giải pháp

## 1. Mục tiêu và ranh giới nghiệp vụ

Trong lập ngân sách và dự báo, người quản lý có thể nhập **một chỉ tiêu ở cấp tổng**, yêu cầu hệ thống **phân rã** xuống các đơn vị con, **phân bổ** chi phí theo driver, chạy **data action** để tính toán/copy dữ liệu, gửi **phê duyệt**, sau đó **khóa kế hoạch** nhằm tránh điều chỉnh không được phép. Chuỗi thao tác nghe có vẻ thống nhất, nhưng mỗi bước là một cơ chế riêng, với điều kiện dữ liệu và quyền truy cập khác nhau.

Bài thuộc chương **Phân tích và kế hoạch** của mô-đun **SAP_FUNCTIONAL**. Người học được yêu cầu cấu hình và kiểm chứng nghiệp vụ SAP trong tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Vì vậy, mục tiêu không chỉ là làm cho dashboard xuất hiện số đúng mà còn chứng minh **nguồn, mô hình, quy tắc phân rã/phân bổ, phiên bản, trách nhiệm phê duyệt và việc chặn ghi sau khóa**.

Tài liệu lấy **SAP Analytics Cloud Planning (SAC Planning)** làm ví dụ chính vì sản phẩm này có các khái niệm data disaggregation, data action, allocation, Calendar và data locking. Tuy nhiên, doanh nghiệp có thể dùng SAP BPC, SAP BW Integrated Planning/BW-IP, SAP IBP, SAP S/4HANA hoặc nền tảng khác cho từng hoạt động lập kế hoạch. **Không áp dụng mặc định tên màn hình, cú pháp hoặc cơ chế khóa của SAC cho các giải pháp đó.** Trước khi thực hiện cần xác nhận sản phẩm, edition, license, release, loại planning model, tích hợp và quyền thực tế.

Sau bài học, người học có thể:

1. Chỉ rõ **hạt dữ liệu** (grain) và cây phân cấp được phép dùng để phân rã chỉ tiêu.
2. Thiết kế và tái tính **quy tắc phân bổ theo driver**, tránh nhân đôi nguồn hoặc lấy sai mẫu số.
3. Kiểm thử **data action** theo tham số, thứ tự bước, write mode, planning area và tính lặp lại.
4. Phân biệt **quyền sửa dữ liệu**, **publish version**, **workflow approval** và **data locking**.
5. Tạo bằng chứng kiểm soát gồm before/after, số liệu chênh, log chạy, phê duyệt, dấu thời gian và thử sửa dữ liệu đã khóa.

> Tất cả mã version, cost center, sản phẩm, tiền và ngày trong ví dụ dưới đây chỉ là dữ liệu học tập. Kết quả tính toán được đặt trong một mô hình giả định và không chứng minh mọi kiểu model SAC đều hỗ trợ chính xác thao tác như nhau.

## 2. Khảo sát khả năng giải pháp trước khi viết test case

### 2.1. Cùng mục tiêu, cơ chế công cụ có thể khác

| Năng lực cần kiểm | SAC Planning – trọng tâm bài | Các giải pháp khác – điều phải xác minh |
|---|---|---|
| Nhập chỉ tiêu cấp tổng và phân rã | **Data disaggregation** từ giá trị tổng về các leaf member trên planning model, tùy cấu hình và quyền | SAP BPC, BW-IP và IBP có thể có logic spreading/disaggregation nhưng công cụ/cấu hình và điều kiện hỗ trợ khác |
| Phân bổ theo nguồn, đích, driver | **Allocation step** trong data action; rule xác định nguồn, đích và cơ sở phân bổ | Một số giải pháp dùng allocation function, planning sequence, operator hoặc quy tắc ứng dụng riêng |
| Tính hàng loạt và sao chép kế hoạch | **Data actions**, có các loại bước tùy model/release như copy, advanced formulas, allocation hoặc cross-model | Không giả định giải pháp nào cũng có object tên “data action” hoặc hỗ trợ tất cả step |
| Chuỗi hoạt động có tham số | Data action/multi action và các chức năng scheduling nếu được bật | Tên chức năng, giao tiếp API, điều kiện hỗ trợ và khả năng chạy theo lịch cần xác minh |
| Gửi kế hoạch để duyệt | **Calendar**, các loại task/process/review có phân công và trạng thái | Workflow của BPC, IBP hoặc hệ thống doanh nghiệp có mô hình phê duyệt riêng |
| Khóa vùng dữ liệu | **Data locking** theo vùng dữ liệu được cấu hình; có owner/permissions và Calendar data-locking task | Một số sản phẩm khóa theo version, time, entity hoặc package; không có nghĩa giống SAC |
| Truy chứng từ kế toán | Kế hoạch SAC có thể dùng dữ liệu tải từ FI/CO hoặc tích hợp | Dữ liệu planning không tự trở thành FI journal entry hay chứng từ MM/SD/PP |

Trong SAC, **planning model** khác **analytic model chỉ phục vụ phân tích**. Các thao tác ghi, phân rã, data action và khóa dữ liệu yêu cầu loại model, tính năng và quyền phù hợp. Ngay trong SAC, **account model** và **model dùng measures** có thể có step, currency conversion hoặc cơ chế aggregation khác nhau; phải đọc giới hạn của chức năng trước khi thiết kế.

### 2.2. Hồ sơ capability bắt buộc

Trước khi chạy thử, tạo một bảng xác nhận tối thiểu:

| Thuộc tính | Ví dụ điền | Giá trị kiểm soát |
|---|---|---|
| Giải pháp và release | SAC Planning, release đang triển khai | Loại bỏ giả định lấy từ sản phẩm/phiên bản khác |
| Planning model | OPEX_PLAN, account hoặc measures model | Xác định chiều, measures, aggregation, hỗ trợ data action |
| Kết nối và dữ liệu | Imported planning data / nguồn tích hợp được duyệt | Phân biệt nguồn actual read-only với vùng plan có thể ghi |
| Planning version | ACT_FY26, BUD_FY27, WORK_FY27 | Tách actual, budget, working và public/private |
| Time granularity | Tháng, quý, năm | Kiểm phân rã qua time và fiscal calendar |
| Dimension hierarchy | Company → cost center; product category → product | Kiểm thành viên lá, orphan, attribute, cấu trúc hiệu lực |
| Data Access Control (DAC) | Theo entity hoặc cost center | Ai có thể xem/sửa vùng nào |
| Data locking | Bật/tắt, driving dimensions, lock owner | Vùng nào bị Open/Restricted/Locked theo quy tắc áp dụng |
| Workflow | Calendar process, reviewer, data-locking task | Xác định “duyệt” có kích hoạt khóa hay chỉ là trạng thái task |
| Action | Action ID, parameters, target area, write mode | Tránh ghi nhầm version/time/company |
| Audit/evidence | Change log, execution log, version compare | Chứng minh kết quả và người thực hiện |

**Thiếu một năng lực đã giả định** phải được ghi là GAP hoặc BLOCKER của thiết kế, không tự tuyên bố chức năng đó có trong mọi bản triển khai.

## 3. Nền tảng dữ liệu: grain, hierarchy, version và loại chỉ tiêu

### 3.1. Xác định hạt kế hoạch

Ví dụ một planning model có các chiều:

~~~text
Version: ACT_FY26 / BUD_FY27 / WORK_FY27
Time: Year → Quarter → Month
Company: C100 / C200
Cost Center: CC00 / CC10 / CC20 / CC30
Product: P1 / P2
Account / Measure: OPEX, Units, Revenue, Margin %
Currency: VND (báo cáo dưới dạng triệu VND)
~~~

Một ô ở cấp tổng (ví dụ **OPEX của C100, quý 1/2027**) là số tổng hợp từ nhiều kết hợp lá. Đối với chỉ tiêu cộng được như chi phí, tổng có thể bằng tổng các cost center, product và month. Nhưng với **tỷ lệ lợi nhuận (Margin %), đơn giá bình quân, tỷ giá hoặc tỷ lệ sử dụng năng lực**, tổng **không thể luôn tính bằng cộng các dòng con**.

Để kiểm đúng:

- Xác định **aggregation type** của account/measure: SUM, AVG, công thức hoặc quy tắc khác.
- Xác định cấp nhập liệu cho phép: parent, leaf, unbooked combinations và các thành viên bị chặn bởi validation.
- Quy định số tổng cần giữ cố định khi phân rã và chiều nào là **driving dimension** của data locking.
- Kiểm currency và UoM trước khi cộng; không lấy VND + EUR hoặc EA + KG làm một tổng.
- Kiểm được dữ liệu nằm ở **public version** nào, trong khi bản sửa của người dùng có thể còn **unpublished**.

### 3.2. Roll-up, disaggregation, allocation và data action là bốn thao tác khác nhau

| Thuật ngữ | Hướng xử lý | Tình huống |
|---|---|---|
| **Aggregation / roll-up** | Lá → nút cha | CC10 600 + CC20 360 + CC30 240 = tổng 1.200 |
| **Disaggregation / spreading** | Giá trị nhập/sửa ở nút tổng → leaf members | Đặt OPEX tổng bằng 1.500; hệ thống cần rải xuống các cell hợp lệ theo rule |
| **Allocation** | Vùng **nguồn** → các vùng **đích** theo driver/rule | Phân bổ chi phí trung tâm CC00 1.200 sang CC10/20/30 theo 50%/30%/20% |
| **Data action** | Thực thi **chuỗi bước có thứ tự**, có thể gồm copy, calculation, allocation… | Copy actual sang budget, tăng 20%, phân bổ theo driver, tính KPI |

Trong SAC Planning, dữ liệu của planning model thường được lưu ở tổ hợp **leaf members**; sửa giá trị ở parent có thể kích hoạt phân rã. Phương pháp và kết quả chịu ảnh hưởng bởi số liệu booked/unbooked, aggregation, disaggregation settings, validation, DAC và lock state. **Không mặc định hệ thống luôn rải đều hoặc luôn rải theo tỷ trọng cũ** nếu chưa kiểm cấu hình và thao tác cụ thể.

## 4. Kiểm chứng data disaggregation

### 4.1. Phân rã theo tỷ trọng hiện hữu

Giả sử tại version **WORK_FY27**, C100, tháng 01/2027, measure **OPEX** (triệu VND) có hai cost center ở cùng một cấp hierarchy:

| Leaf | Trước chỉnh sửa | Tỷ trọng hiện hữu |
|---|---:|---:|
| CC10 | 300 | 75% |
| CC20 | 100 | 25% |
| **Parent C100** | **400** | **100%** |

Planner nhập tổng mới **600**. Nếu thiết kế nghiệp vụ yêu cầu **phân rã theo tỷ trọng hiện hữu** và vùng dữ liệu cho phép ghi:

\[
\begin{aligned}
Q_{\mathrm{CC10}} &= 600\times 75\% = 450\\
Q_{\mathrm{CC20}} &= 600\times 25\% = 150\\
\sum Q_{\mathrm{leaf}} &= 600
\end{aligned}
\]

Chênh tổng là **+200**; CC10 tăng **150**, CC20 tăng **50**. Nếu người dùng mong muốn chia đều 300/300 thì số trên **không khớp kỳ vọng**, dù thao tác vẫn có thể đúng theo rule hiện hành. Vì vậy test case phải ghi **kiểu disaggregation** và kết quả leaf kỳ vọng.

### 4.2. Ba biến thể cần test riêng

1. **Equal spread:** nếu được cấu hình và cho phép, parent 600 chia hai leaf hợp lệ → 300 và 300.
2. **Weighted spread:** parent 600 theo tỷ trọng 75%/25% → 450 và 150.
3. **Vùng bị hạn chế:** CC20 đang bị khóa hoặc người chạy không có quyền ghi. Không được kỳ vọng tùy tiện rằng hệ thống chắc chắn tự dồn toàn bộ số chênh sang CC10. Phải kiểm disaggregation settings và kết quả thật: có thể bị chặn, cảnh báo, loại leaf không hợp lệ hoặc xử lý theo phạm vi được phép.

Các test trọng yếu khác:

- **Unbooked data:** leaf chưa có số có tham gia phân rã hay không? Việc tạo booked data mới có hợp lệ?
- **Time:** nhập tổng quý nhưng chỉ tháng 01–03 được phép, không ghi lan sang quý khác.
- **Hierarchy:** leaf thuộc đúng cost center tại ngày/kỳ đang xét; không bỏ một thành viên do filter.
- **Non-additive measure:** % hoặc price rate phải tính từ số cơ sở thích hợp, không phân rã như khoản tiền.
- **Data lock, DAC, validation:** cell bị cấm hoặc locked không nhận kết quả ghi ngoài ý muốn.
- **Round-off:** giá trị sau làm tròn vẫn roll-up về tổng theo ngưỡng dung sai.
- **Hidden dimensions:** bảng chỉ hiển thị cost center nhưng còn product, time, company không nằm trên axes; tổng nhập có thể trải trên các tổ hợp này.

### 4.3. Tiêu chí nghiệm thu cho phân rã

Một ca PASS khi **tổng các leaf sau chỉnh sửa = mục tiêu** trong dung sai đã được duyệt, tỷ trọng/driver đúng, **không thay các member ngoài phạm vi**, lock/security được tôn trọng và toàn bộ thay đổi có thể được publish hợp lệ. Không kết luận PASS chỉ vì nhìn thấy số **600** ở parent mà chưa mở leaf và kiểm published data.

## 5. Kiểm chứng allocation: nguồn, driver, đích và chống cộng trùng

### 5.1. Ví dụ phân bổ chi phí trung tâm

Trong **BUD_FY27**, C100, Q1/2027, có **chi phí chung 1.200 triệu VND** được giữ tại source cost center **CC00**. Theo chính sách kế hoạch ví dụ, phân bổ cho ba đơn vị hưởng chi phí bằng driver được phê duyệt:

| Cost center đích | Driver | Tỷ trọng | Planned allocation |
|---|---:|---:|---:|
| CC10 | 50 đơn vị driver | 50% | **600** |
| CC20 | 30 đơn vị driver | 30% | **360** |
| CC30 | 20 đơn vị driver | 20% | **240** |
| **Tổng** | **100** | **100%** | **1.200** |

Phép tính:

\[
\text{Allocated}_{i}
= \text{Source amount}\times
\frac{\text{Driver}_{i}}{\sum_{\text{eligible target}}\text{Driver}}
\]

Ví dụ CC20: \(1.200 \times 30/100 = 360\) triệu VND.

Nếu thiết kế yêu cầu **source CC00 được phân bổ hết và không còn trong tổng kế hoạch tính cho mục đích này**, phải kiểm write mode và các movement:

~~~text
Trước allocation:
  CC00 = 1.200
  CC10 = 0; CC20 = 0; CC30 = 0
  Tổng phạm vi = 1.200

Sau allocation hoàn tất, với rule giải phóng source:
  CC00 = 0
  CC10 = 600; CC20 = 360; CC30 = 240
  Tổng phạm vi = 1.200
~~~

**Không có quy tắc chung rằng mọi allocation step tự động xóa source.** Source có thể được giữ hoặc giảm/ghi bù tùy write mode và thiết kế. Nếu vừa giữ CC00 = 1.200, vừa cộng CC10/20/30 = 1.200 vào cùng một tổng, số bị **double-count thành 2.400**. Phải kiểm nguồn nào là data source cho báo cáo và rule offset/clearing nào được triển khai.

### 5.2. Phân bổ tiếp theo theo product

Giả sử từng cost center được chia sang hai nhóm sản phẩm với driver **khác nhau tại từng cost center**:

| Cost center | Tổng đã nhận | % P1 | P1 | % P2 | P2 |
|---|---:|---:|---:|---:|---:|
| CC10 | 600 | 60% | **360** | 40% | **240** |
| CC20 | 360 | 25% | **90** | 75% | **270** |
| CC30 | 240 | 50% | **120** | 50% | **120** |
| **Tổng** | **1.200** | | **570** | | **630** |

Kiểm tra:

- Mỗi hàng: P1 + P2 bằng tổng được phân bổ vào cost center.
- Mỗi cột: P1 **570**, P2 **630**, tổng **1.200**.
- Nếu thêm dimension time, tổng Q1 của Jan–Mar theo quy tắc đã phê duyệt vẫn phải giữ **1.200**; không cộng chi phí theo cost center rồi **lại cộng** số theo product như hai bộ chi phí độc lập.

Đây là **hai góc cắt của một tập dữ liệu đã phân bổ**, không phải hai khoản chi phí cộng dồn. Nếu cấu hình tạo giao dịch trung gian, cần đánh dấu/loại nguồn đã offset đúng trước khi trình bày.

### 5.3. Các biến thể allocation phải kiểm

| Tình huống | Kiểm tra chính |
|---|---|
| Driver bằng 0 hoặc trống | Cảnh báo/ngoại lệ hay quy tắc fallback được duyệt? Không chia cho 0 |
| Tổng driver khác 100 | Tính tỷ trọng từ tổng driver thực, không coi số 50/30/20 là phần trăm nếu đơn vị không phải % |
| Driver có âm | Có cho phép driver âm không, có tạo allocation âm ngoài mong muốn? |
| Target không tồn tại/unbooked | Có tạo cell mới không, rule validation và DAC cho phép không? |
| Source và target cùng member | Có vô tình phân bổ vòng lặp hoặc nhân đôi lượng? |
| Cùng nhiều cost center/period | Driver được tính **theo từng nguồn/kỳ** hay dùng chung một tổng global? |
| Local currency khác nhau | Có bước conversion hợp lệ không; không phân bổ trực tiếp VND vào cell EUR |
| Source đã khóa, target mở | Action có đọc được source và ghi được target theo quyền/lock không? |
| Target đã khóa | Hành vi bị chặn, bỏ qua hoặc cảnh báo phải được kiểm bằng execution/publish result |
| Action chạy lần hai | Không tăng thêm 600/360/240 nếu quy tắc yêu cầu **idempotent** |

Trong SAC, allocation có thể được định nghĩa dưới dạng **allocation step và allocation rules trong data action**. Các tính năng legacy đã thay đổi theo release; phải dùng hướng dẫn của sản phẩm đang triển khai, không sao chép cách cấu hình allocation legacy vào thiết kế mới.

## 6. Data action: kiểm đúng thứ tự, tham số và khả năng chạy lại

### 6.1. Ví dụ pipeline kế hoạch

Giả sử C100 lập ngân sách **Q1/2027** theo các quy tắc đã được duyệt:

- Chỉ tiêu OPEX thực tế cơ sở từ Q1/2026 là **1.000 triệu VND**, trên version **ACT_FY26**.
- Mục tiêu BUD_FY27 cho Q1/2027 = **Actual cơ sở × 120% = 1.200 triệu VND**.
- Khoản 1.200 này được đặt tại **CC00** trước khi phân bổ.
- Driver CC10/CC20/CC30 = **50/30/20**; sau đó chia P1/P2 theo bảng mục 5.
- Đơn vị và tiền tệ trong toàn bộ ví dụ thống nhất là **triệu VND**, không có chuyển đổi tiền, thuế hoặc ngoại lệ intercompany.

Một data action có thể được thiết kế theo trình tự nghiệp vụ:

~~~text
DATA ACTION: DA_OPEX_BUDGET
Parameters: pCompany=C100, pTargetVersion=BUD_FY27,
            pTargetQuarter=2027Q1, pSourceQuarter=2026Q1

1. Validate parameter scope, target version and model permissions.
2. Copy approved actual base 1.000 into target staging area.
3. Calculate budget target = 1.000 * 1.20 = 1.200.
4. Replace/initialize authorized target region (not accumulate).
5. Allocate CC00 1.200 to CC10/CC20/CC30 with drivers 50/30/20.
6. Split cost center results to products using approved local weights.
7. Run reconciliation: target totals 1.200, no residual/unintended write.
8. Present execution status; review and publish via approved process.
~~~

Đây là **pseudocode mô tả nghiệp vụ**, không phải cú pháp SAP Advanced Formulas có thể chạy trực tiếp. Các bước copy, allocation, calculation, conversion và deletion có khả năng hỗ trợ/giới hạn khác nhau theo model và release. Ví dụ **cross-model copy** hoặc **copy step** không có nghĩa tự đổi được currency; một số step conversion chỉ được hỗ trợ với loại model nhất định. Phải đối chiếu mô tả step thực tế trước khi triển khai.

### 6.2. Đối chiếu trước và sau

| Điểm kiểm | Before | Expected after |
|---|---:|---:|
| Actual 2026Q1 – nguồn read-only | 1.000 | **1.000 (không đổi)** |
| Budget 2027Q1 – CC00 source/staging | 0 hoặc nguồn đang chuẩn bị | **0 sau phân bổ hoàn tất** nếu rule yêu cầu clear source |
| Budget 2027Q1 – CC10 | 0 | **600** |
| Budget 2027Q1 – CC20 | 0 | **360** |
| Budget 2027Q1 – CC30 | 0 | **240** |
| Budget 2027Q1 – tổng cost center đích | 0 | **1.200** |
| Budget 2027Q1 – P1/P2 | 0 | **570 / 630** |
| Các company/time khác | Không thuộc phạm vi | **Không thay đổi** |

**Kiểm lặp lại:** chạy lần 1 ra 1.200. Nếu chạy lần 2 cùng tham số mà ra 2.400, action đang **append/add** khi yêu cầu **replace**, hoặc nguồn/staging chưa được xử lý đúng. Một action idempotent được thiết kế phù hợp phải cho **cùng kết quả cuối** khi chạy lặp với cùng đầu vào, ngoại trừ những thay đổi có chủ đích được ghi trong thiết kế.

### 6.3. Phạm vi thực thi không được lớn hơn quyền đã duyệt

Trước khi chạy, xác định:

- **Version nguồn/đích**: đừng copy BUD_FY27 vào ACT_FY26 hoặc ghi sang forecast chính thức.
- **Company/cost center/time/product scope**: tham số bị bỏ trống có dẫn tới toàn bộ model hay không?
- **Planning area và unbooked cells**: action có thể tạo các tổ hợp mới ngoài bảng đang hiển thị; cần xác minh filter và performance.
- **Write mode**: overwrite, append, clear/replace hoặc chế độ tương ứng của step.
- **Transaction behavior**: nếu một vùng bị khóa hoặc action lỗi giữa chừng, hệ thống thực tế xử lý thành công từng phần, rollback hay publish warning? Không đoán.
- **Authorization**: người tạo action và người **run** action có thể có quyền khác nhau; kiểm model, data access, version và lock owner.
- **Bằng chứng**: action ID/revision, parameters, người chạy, thời gian, execution log, before/after snapshot, exception.

Đối với quy trình nhiều bước, có thể cần **multi action** hoặc Calendar scheduling theo khả năng phiên bản SAC. Việc schedule thành công chỉ có nghĩa nhiệm vụ đã được lên lịch; **không chứng minh số liệu đã chạy, đã publish hoặc đã được phê duyệt**.

## 7. Phê duyệt, publish và data locking: ba trạng thái khác nhau

### 7.1. Tách quyền và trạng thái

| Cơ chế | Mục đích | Có thay thế cơ chế khác không? |
|---|---|---|
| **Data Access Control/role permissions** | Quy định ai có thể đọc, ghi hoặc duy trì model/version/member | Không phải một bước phê duyệt kế hoạch |
| **Private/public version và publish** | Quản lý thay đổi làm việc và cập nhật số liệu lên phiên bản chung | Publish không tự đồng nghĩa “Finance đã duyệt” |
| **Calendar task/review** | Phân công người nhập, reviewer, deadline, phê duyệt/từ chối theo quy trình | Task approved không nhất thiết tự khóa số liệu |
| **Data locking** | Khóa hoặc hạn chế sửa một **vùng dữ liệu** của planning model theo quyền và owner | Không tự thay thế chứng cứ review hoặc phê duyệt |
| **Validation rules** | Chặn/cảnh báo những tổ hợp dữ liệu không hợp lệ theo cấu hình | Không tương đương workflow approval |
| **Business sign-off/export** | Lưu trách nhiệm và bản dữ liệu được chốt | Không bảo vệ dữ liệu kỹ thuật nếu phiên bản vẫn cho ghi |

Trong SAC, khi sửa **public version**, người dùng có thể làm việc trên bản thay đổi chưa publish; chính sách quyền/validation/data lock được thực thi ở thời điểm thích hợp, đặc biệt khi **publish**. Nếu có dữ liệu không được phép cập nhật, kết quả publish có thể thông báo một phần dữ liệu không được ghi; phải kiểm thông báo và **published result**, không chỉ xem giá trị trên bản chỉnh sửa tạm.

**Dữ liệu được Finance duyệt nhưng chưa publish** sẽ khiến người khác chưa thấy kết quả cuối; **đã publish nhưng chưa khóa** vẫn có thể được sửa bởi người có quyền; **đã khóa nhưng task chưa duyệt** là lỗi trình tự kiểm soát.

### 7.2. Một luồng quản trị hợp lệ

~~~mermaid
flowchart TD
    A["Planner tạo working/private version hoặc edit public version"] --> B["Nhập, disaggregate, allocation, data action"]
    B --> C["Kiểm tổng, đối chiếu nguồn và kiểm phạm vi ghi"]
    C --> D["Submit cho reviewer qua Calendar / workflow được duyệt"]
    D --> E{"Reviewer duyệt?"}
    E -- "Không" --> F["Trả về chỉnh sửa và ghi lý do"]
    F --> B
    E -- "Có" --> G["Publish/ghi bản kế hoạch chính thức có kiểm soát"]
    G --> H["Đối chiếu lại published values và kết quả validation"]
    H --> I["Owner thiết lập data lock cho đúng version/entity/time"]
    I --> J["Negative test: sửa trực tiếp, publish hoặc chạy action lên vùng khóa"]
    J --> K["Lưu sign-off, snapshot và lock evidence"]
~~~

Đây là **mẫu quy trình đề xuất**. Trên SAC, **Calendar data locking task** có thể được thiết lập tự động hoặc giao cho người chịu trách nhiệm thực hiện theo điều kiện/permission và model settings. Không có nghĩa mọi Calendar review task đều mặc định tạo data lock. Nếu muốn khóa ngay sau khi duyệt, phải **thiết kế dependency và nhiệm vụ lock** có kiểm chứng.

### 7.3. Khóa đúng slice kế hoạch

Giả sử Finance đã duyệt ngân sách:

~~~text
Model: OPEX_PLAN
Version: BUD_FY27 (public)
Company: C100
Time: 2027Q1 (Jan, Feb, Mar)
Account: OPEX (nếu là chiều điều khiển/được xét trong lock design)
Lock state: Locked
Owner: Finance C100 theo chính sách được duyệt
~~~

Trong ví dụ, company **C200** và quý **Q2/2027** vẫn mở để tiếp tục lập kế hoạch. Do đó người kiểm thử cần thử:

1. Người dùng bình thường đổi số **C100/2027Q1** → phải được bảo vệ theo lock/security đã cấu hình.
2. Người dùng tương ứng đổi **C200/2027Q1** hoặc **C100/2027Q2** → phải tuân thủ quyền/validation của vùng đó, không bị khóa nhầm do filter quá rộng.
3. Data action nhắm vào C100/2027Q1 → phải tôn trọng ràng buộc trong kết quả thực thi/publish; nếu có warning/partial publish, ghi rõ dòng nào được/không được cập nhật.
4. Người có trách nhiệm mở khóa → kiểm quyền, lý do, dấu thời gian và thủ tục tái phê duyệt nếu chỉnh kế hoạch đã chốt.

Phạm vi lock thực tế phụ thuộc **driving dimensions** được cấu hình. Không thể tuyên bố chỉ cần nhập một filter trên trường bất kỳ là mọi mức chi tiết tự khóa như kỳ vọng. Cần xem state trên model, owner và tất cả tổ hợp leaf có liên quan.

### 7.4. Phân biệt Open, Restricted và Locked

Khi thiết kế **data locking** trong SAC, có các trạng thái và quyền sở hữu/điều khiển theo cấu hình; người dùng bình thường và **lock owner** có thể có quyền khác nhau. Vì thế test acceptance không chỉ là “đã thấy chữ Locked”:

- Xác định người thử ở role nào; **lock owner hoặc administrator** có thể có quyền quản trị khác planner thường.
- Xác định model đã **bật data locking** và có owner/driving dimensions phù hợp.
- Thử **sửa một leaf**, **sửa parent có disaggregation**, **publish**, **run data action**, **copy vào target** và **thao tác mở khóa** theo phạm vi kiểm thử.
- Xác nhận vùng Open/Restricted/Locked cho từng test user đúng chính sách; không đánh đồng Restricted với Locked.
- Kiểm các thay đổi bị từ chối vẫn **không xuất hiện trên published public version**.

## 8. Tình huống tổng hợp: lỗi sau phê duyệt và khóa

Giả sử số liệu C100/Q1/2027 theo mục 5 đã được Finance duyệt, publish và khóa: tổng **1.200 triệu VND** tại các CC10/20/30 (600/360/240), product P1/P2 (570/630). Trong khi đó C200/Q1 vẫn mở.

Một người chạy **DA_OPEX_BUDGET** cho cả C100 và C200 thay vì chỉ C200. Có ba câu hỏi độc lập:

1. **Scope:** tham số company của action có giới hạn C200 đúng ý định hay không? Nếu không, trước tiên đó là **lỗi thiết kế/điều hành scope**.
2. **Enforcement:** khi target C100 đang khóa, action có cảnh báo, bỏ qua hoặc cho một số thay đổi trên bản chưa publish? Phải đọc log và **public-version published values** theo release/quyền, không đoán toàn bộ action rollback.
3. **Evidence:** kết quả C100 còn 600/360/240 và 570/630 sau lần chạy chứ? Nếu không còn, phải kiểm người chạy có quyền đặc biệt, khóa có đủ driving dimension hoặc data lock đã bị mở/chuyển state không.

**Kết luận kiểm soát đúng:** một action chạy không lỗi về mặt kỹ thuật **không đồng nghĩa PASS**. Phải chứng minh C100 đã khóa **không đổi**, C200 được cập nhật đúng quy tắc, các tham số và log minh bạch, không phát sinh double count. Nếu hành vi cấu hình khác dự kiến, mở defect hoặc yêu cầu thay đổi thiết kế trước khi chốt kế hoạch.

## 9. Kịch bản kiểm thử theo từng tầng

| Test ID | Mục đích | Kỳ vọng/tiêu chí PASS |
|---|---|---|
| **DIS-01** | Sửa parent 400 → 600 theo 75/25 | Leaf 450/150, tổng 600 |
| **DIS-02** | Dùng equal spreading | Leaf 300/300 nếu cấu hình hỗ trợ/được chọn |
| **DIS-03** | Một leaf bị khóa hoặc thiếu write access | Không ghi trái phép; xem warning/khả năng phân rã còn lại |
| **DIS-04** | Unbooked leaf và validation | Chỉ tạo/chỉnh các tổ hợp hợp lệ, không nhân đôi member |
| **DIS-05** | Non-additive measure | Không cộng %/rate như OPEX, xác minh công thức |
| **ALC-01** | CC00 1.200, driver 50/30/20 | CC10 600, CC20 360, CC30 240 |
| **ALC-02** | Phân bổ tiếp P1/P2 | P1 570, P2 630; tổng giữ 1.200 |
| **ALC-03** | Driver tổng 0/missing | Có ngoại lệ/guard rule, không phát sinh NaN hoặc chia 0 |
| **ALC-04** | Source còn 1.200 sau allocation | Báo cáo không đếm cùng nguồn và đích hai lần; kiểm write mode |
| **ACT-01** | Copy actual 1.000 × 120% | Budget Q1 = 1.200, actual không đổi |
| **ACT-02** | Chạy action hai lần cùng input | Kết quả cuối đúng 1.200 nếu mục tiêu idempotent |
| **ACT-03** | Tham số company/time thiếu hoặc sai | Chặn hoặc giới hạn đúng theo thiết kế; không ghi ngoài scope |
| **ACT-04** | Target chứa locked leaf | Không có thay đổi trái phép trên public version; log/publish evidence |
| **APR-01** | Reviewer từ chối | Task/decision ghi lý do; dữ liệu không được coi là approved |
| **APR-02** | Reviewer duyệt nhưng chưa publish | Chỉ đánh dấu approved workflow, không tuyên bố public version đã cập nhật |
| **PUB-01** | Publish version đã được duyệt | Published amount đúng; kiểm conflict/warning/partial results |
| **LCK-01** | Khóa C100/2027Q1 | Planner không sửa được vùng đã khóa theo policy |
| **LCK-02** | C200 Q1 và C100 Q2 chưa khóa | Không bị khóa nhầm; vẫn phải tuân thủ DAC/validation |
| **LCK-03** | Authorized unlock/relock | Có quyền, approval, audit evidence và kết quả hậu kiểm |
| **INT-01** | So SAC plan với FI/CO actual | Cùng period, cost center, currency, account, tránh so plan với bút toán FI như một nguồn |

Mỗi test cần có **before, thao tác, expected, actual, trạng thái thực thi, quyền user, version, thời gian và bằng chứng**. Không đánh dấu PASS toàn bộ nếu chỉ xem tổng dashboard mà chưa kiểm leaf và các cell bị hạn chế.

## 10. Quy trình kiểm chứng thực tế theo vai trò SAP Functional

### Bước 1 — Khóa mục tiêu và mô hình

Chốt **model, version nguồn/đích, scenario, company, cost center, product, account/measure, currency, time**. Xác nhận dữ liệu từ FI/CO/SD/MM nếu có đã đúng kỳ và được chuyển sang planning model theo mapping; **actual** được quản trị như nguồn so sánh, còn **budget** là dữ liệu kế hoạch.

### Bước 2 — Kiểm master và quyền

Xem dimension members/hierarchy, thuộc tính currency/UoM, measure aggregation, account formulas, validation rules, DAC, data locking settings và người có quyền edit/publish. Đánh dấu những tổ hợp được phép/không được phép ghi.

### Bước 3 — Chụp before-snapshot

Trích cùng grain cho toàn bộ nguồn và target; lưu **version, company, period, cost center, product, amount, currency**. Đặt expected values trong một bảng tính độc lập hoặc workpaper với công thức đã được duyệt.

### Bước 4 — Thử phân rã và phân bổ

Thử một parent, mở toàn bộ leaf và tính lại tỷ trọng/driver. Với allocation, so **source, target, clearing/write mode** và tổng cân đối. Lặp lại với driver 0, unbooked, phần tử locked và quyền ghi thiếu.

### Bước 5 — Chạy data action có tham số

Lưu **action ID/revision**, tham số, người chạy, start/end/status, execution log, phạm vi dữ liệu bị ghi. Kiểm số budget và source actual riêng, chạy lại khi cần để xác minh tính lặp lại và không cộng dồn ngoài dự kiến.

### Bước 6 — Review, publish và khóa

Chuyển workflow cho reviewer đúng trách nhiệm, ghi approve/reject và comment. Publish bản được duyệt theo quy trình, kiểm **published results** rồi thiết lập data lock đúng phiên bản và vùng dữ liệu. Nếu sử dụng Calendar data locking task, kiểm dependency/permission để tránh task hoàn tất nhưng lock chưa được thiết lập.

### Bước 7 — Negative test sau khóa

Với một planner không có quyền quản trị, thử sửa trực tiếp, sửa parent và chạy data action nhắm vào vùng đã khóa; kiểm kết quả publish, trạng thái và log. Đồng thời thử vùng chưa khóa để chứng minh không khóa quá rộng.

### Bước 8 — Bàn giao và truy vết

Lưu **source→planning model mapping, rule design, action version, model/version, run log, approved snapshot, lock scope, owner và hậu kiểm**. Nếu có thay đổi sau duyệt, lập yêu cầu mở khóa, điều chỉnh, review và relock; không âm thầm sửa bản đã chốt.

## 11. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm? | Hướng xử lý |
|---|---|---|
| “Nhập tổng 600 thì hệ thống chắc rải đều” | Cấu hình disaggregation có thể theo tỷ trọng cũ hoặc quy tắc khác | Kiểm leaf, method, booked/unbooked, lock |
| “Allocation đã chạy thì source luôn bằng 0” | Write mode có thể giữ nguồn, gây báo cáo double count | Kiểm source clearing/offset, target và tổng |
| “Driver 50/30/20 luôn là 50%/30%/20%” | Nếu tổng driver khác 100 thì tỷ lệ khác | Chuẩn hóa driver trên tổng eligible targets |
| “Data action không lỗi nghĩa là mọi cell đã được ghi” | Khả năng hạn chế theo quyền/lock và publish | Đọc log và kết quả dữ liệu cuối |
| “Chạy lại action chỉ làm mới số liệu” | Append mode có thể cộng dồn | Test idempotency và write mode |
| “Bản private version đã là ngân sách chung” | Người khác có thể chưa nhìn thấy thay đổi | Kiểm publish sang public version |
| “Calendar approved = plan locked” | Approval và data locking là cơ chế riêng | Kiểm lock task và trạng thái data slice |
| “Một user admin sửa được thì lock không hoạt động” | Quyền owner/admin có thể khác planner thường | Dùng đúng persona để negative test |
| “Total khớp nghĩa là dữ liệu đúng” | Có thể phân rã sai cost center/product hoặc sai currency | So từng chiều và nguồn |
| “Plan đã tính là FI document” | Planning model không tự ghi sổ FI/CO | Phân biệt kế hoạch, actual và cơ chế tích hợp |

## 12. Checklist nghiệm thu

| Kiểm soát | Điều kiện PASS | Bằng chứng |
|---|---|---|
| Capability fit | Xác nhận SAC Planning edition/release/model có đủ chức năng | Capability matrix, tài liệu release |
| Grain và hierarchy | Tổng/leaf, member, time, currency, account được định nghĩa | Model design, hierarchy export |
| Disaggregation | Parent = tổng leaf, phương pháp phân rã đúng | Before/after leaf table, user và option |
| Allocation | Driver/target/clearing đúng; source không bị đếm trùng | Allocation rule, workpaper và số tổng |
| Data action | Tham số, scope, step order, write mode, result đúng | Action definition, run log và snapshot |
| Idempotency | Lặp với đầu vào không đổi không gây cộng dồn sai | Test run 1/2 comparison |
| Security | DAC/role/validation được xét khi sửa/publish | Persona tests, permission evidence |
| Version | Actual, working, budget được tách, public publish đúng | Version management, public result |
| Approval | Reviewer và quyết định có thời điểm/ý kiến rõ | Calendar task/review history |
| Data lock | Slice đúng version/company/time đã khóa, không khóa quá rộng | Data lock view, owner, negative tests |
| Exception | Có xử lý driver 0, unbooked, locked target, partial publish | Test evidence/defect log |
| Finance integration | Có đối chiếu kế hoạch với actual tại cùng kỳ, đơn vị | Source-to-model bridge, currency/UoM |
| Hậu kiểm | Dữ liệu published sau khóa còn đúng số approved | Snapshot, sign-off, audit log |

## 13. Bài tập thực hành có lời giải

Đây là **tình huống độc lập**, không cộng với ví dụ 1.200 triệu VND ở mục 5. Mô hình SAC Planning giả định có company **C100**, version actual cơ sở **ACT_FY26**, budget **BUD_FY27**, account **OPEX**, quý Q1, ba cost center và hai product. Đơn vị là **triệu VND**, không có currency conversion, thuế hoặc các số điều chỉnh khác.

Dữ liệu:

- Q1/2026 actual được duyệt để làm base = **900**.
- Kế hoạch Q1/2027 bằng base tăng **10%**.
- Chi phí đi qua source CC00 rồi phân bổ **hết** sang: CC10 driver **40**, CC20 driver **35**, CC30 driver **25** (tổng driver 100).
- Product split tại mỗi cost center: CC10: P1/P2 **50%/50%**; CC20: **60%/40%**; CC30: **20%/80%**.
- Sau khi Finance review và publish, **CC10 của C100, Q1/2027** được khóa; **CC20 và CC30** chưa khóa. Một yêu cầu nghiệp vụ **độc lập sau đó** muốn tăng tổng budget thêm **60** nhưng **giữ CC10 = số đã duyệt**, phần 60 chỉ chia giữa CC20 và CC30 theo tỷ lệ driver tương đối **35:25**. Đây là một yêu cầu thay đổi cần phê duyệt trước khi triển khai, không phải thao tác tự động của disaggregation.

**Yêu cầu:**

1. Tính budget tổng, lượng phân bổ cho CC10/CC20/CC30 và tổng P1/P2.
2. Nếu CC00 vẫn giữ nguyên budget source sau khi ghi sang CC10/20/30, tổng sai bao nhiêu và cần kiểm gì?
3. Theo quy tắc thay đổi được duyệt của bài toán, tính phần tăng 60 cho hai cost center còn mở và kết quả cuối khi **không thay CC10**.
4. Nêu ba bằng chứng để khẳng định khóa kế hoạch có hiệu lực trên public version.
5. Nếu action chạy lại và budget tổng 990 tăng lên 1.980 dù base actual không đổi, lỗi có thể nằm ở đâu?

<details>
<summary>Đáp án tự đối chiếu</summary>

**1. Budget ban đầu:** \(900\times1{,}10 = 990\) triệu VND.

| Cost center | Phân bổ budget | P1 | P2 |
|---|---:|---:|---:|
| CC10 (40%) | **396** | 198 | 198 |
| CC20 (35%) | **346,5** | 207,9 | 138,6 |
| CC30 (25%) | **247,5** | 49,5 | 198 |
| **Tổng** | **990** | **455,4** | **534,6** |

Các phép kiểm: 396 + 346,5 + 247,5 = **990**; 455,4 + 534,6 = **990**.

**2. Double count:** nếu CC00 vẫn là 990 và các CC đích đã có 990 mà báo cáo cộng cả hai lớp, tổng sai thành **1.980**, cao hơn đúng **990**. Kiểm write mode, source clearing/offset và việc report có cộng các trung gian đã được phân bổ không.

**3. Phân bổ phần tăng trong phạm vi mở:** residual tăng **60** được phân chia theo driver **35:25**; CC20 nhận \(60\times35/60 = 35\), CC30 nhận \(60\times25/60 = 25\). Số mới: CC10 = **396** (không đổi), CC20 = **381,5**, CC30 = **272,5**; tổng = **1.050**. Đây là phép tính cho một **change request được duyệt**, không cho phép action ghi vào CC10 đã khóa.

**4. Bằng chứng lock:** (i) xem status/owner và driving dimensions của đúng slice **C100/BUD_FY27/Q1**, (ii) planner thường thử sửa/publish vào CC10 bị từ chối hoặc không có thay đổi published theo policy, (iii) thử sửa vùng mở CC20/CC30 vẫn phù hợp DAC; có log/sign-off và snapshot đối chiếu CC10 vẫn 396.

**5. Chạy lại bị nhân đôi:** kiểm append/add write mode, source CC00 chưa được clear, target chưa replace hoặc action có hai bước cùng tạo dữ liệu. Xem run logs, version/filters, before/after chi tiết và test idempotency.

</details>

## 14. Tài liệu tham khảo và lưu ý theo phiên bản

Các chủ đề đối chiếu trên **SAP Help Portal – SAP Analytics Cloud** (https://help.sap.com/docs/SAP_ANALYTICS_CLOUD) gồm:

- **Distribute Data With Data Disaggregation / Disaggregation of Values During Data Entry**: leaf members, input cấp tổng và các quy tắc phân rã theo model.
- **Adding an Allocation Step / Learn About Allocations in Data Actions**: source, target, driver, write mode và allocation rules.
- **Data Actions / Add Steps to Your Data Actions**: khả năng theo step, giới hạn model, copying, formulas và action execution.
- **Planning on Public Versions / Requirements for Publishing Public Versions**: edit mode, private working changes, publish và quyền liên quan.
- **Use the Calendar to Organize Your Collaborative Planning Processes / Schedule Data Locks in the Calendar**: review tasks, dependency, data locking tasks.
- **Configuring Data Locking / Learn About Data Security in Your Model**: driving dimensions, ownership, locked data, data access và validation.

Nếu dự án dùng **SAP IBP, SAP BPC, BW Integrated Planning hoặc một giải pháp planning khác**, dùng **tài liệu sản phẩm đó** để thiết kế phép phân rã, phân bổ, workflow và khóa; không chuyển nguyên mẫu test SAC mà thiếu xác minh. Trên mọi giải pháp, nguyên tắc nghiệp vụ vẫn là **đúng phạm vi dữ liệu → đúng công thức → đúng người phê duyệt → đúng version được publish → đúng khóa và khả năng truy vết**.
